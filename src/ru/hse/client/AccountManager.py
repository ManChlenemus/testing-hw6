from collections import deque
from threading import Lock

from ru.hse.Account import Account
from ru.hse.IAccountDataSource import IAccountDataSource
from ru.hse.IAuthorizationSource import IAuthorizationSource
from ru.hse.OperationException import OperationException
from ru.hse.OperationResponse import OperationResponse


class AccountManager:
    _COMMUNICATION_ERRORS = {
        OperationResponse.CONNECTION_ERROR,
        OperationResponse.UNDEFINED_ERROR,
    }
    _REGISTER_REMOTE_ERRORS = _COMMUNICATION_ERRORS | {
        OperationResponse.ALREADY_INITIATED,
    }
    _LOGIN_REMOTE_ERRORS = _COMMUNICATION_ERRORS | {
        OperationResponse.NO_USER_INCORRECT_PASSWORD,
        OperationResponse.ALREADY_LOGGED,
    }
    _LOGOUT_REMOTE_ERRORS = _COMMUNICATION_ERRORS | {
        OperationResponse.NOT_LOGGED,
        OperationResponse.INCORRECT_SESSION,
    }

    def __init__(
        self,
        serv: IAuthorizationSource | None,
        server_accounts_data: IAccountDataSource | None,
    ) -> None:
        self.server_auth_data: IAuthorizationSource
        self.server_accounts_data: IAccountDataSource
        self.exceptions_list: deque[OperationException] = deque()
        self.accounts_lock = Lock()
        self.exceptions_lock = Lock()
        self.active_accounts: dict[str, Account] = {}
        self.init(serv, server_accounts_data)

    @staticmethod
    def get_encoded_password(password: str | None = None) -> str | None:
        return f"encoded_{password}" if password else None

    def init(
        self,
        auth_source: IAuthorizationSource | None,
        data_source: IAccountDataSource | None,
    ) -> None:
        if hasattr(self, "server_auth_data"):
            raise OperationException(
                OperationResponse(OperationResponse.ALREADY_INITIATED)
            )
        if not auth_source or not data_source:
            raise OperationException(OperationResponse(OperationResponse.NULL_ARGUMENT))
        self.server_auth_data = auth_source
        self.server_accounts_data = data_source

    def _record(self, code: int, body: object = None) -> None:
        self.register_exception(OperationException(OperationResponse(code, body)))

    def _record_response(self, response: OperationResponse, codes: set[int]) -> None:
        if response.code in codes:
            self.register_exception(OperationException(response))
        else:
            self._record(OperationResponse.INCORRECT_RESPONSE, response)

    def _save_account(
        self, login: str, response: OperationResponse, error_codes: set[int]
    ) -> Account | None:
        if response.code == OperationResponse.SUCCEED and isinstance(
            response.body, Account
        ):
            self.active_accounts[login] = response.body
            return response.body
        self._record_response(
            response, error_codes | {OperationResponse.INCORRECT_RESPONSE}
        )
        return None

    def register(self, login: str | None, password: str | None) -> Account | None:
        encoded = self.get_encoded_password(password)
        if not login or encoded is None:
            self._record(OperationResponse.NULL_ARGUMENT)
            return None
        with self.accounts_lock:
            if login in self.active_accounts:
                self._record(OperationResponse.ALREADY_INITIATED)
                return None
            response = self.call_register(login, encoded)
            return self._save_account(
                login,
                response,
                self._COMMUNICATION_ERRORS | {OperationResponse.ALREADY_LOGGED},
            )

    def login(self, login: str | None, password: str | None) -> Account | None:
        encoded = self.get_encoded_password(password)
        if not login or encoded is None:
            self._record(OperationResponse.NULL_ARGUMENT)
            return None
        with self.accounts_lock:
            active_account = self.active_accounts.get(login)
            if active_account is not None:
                self._record(
                    OperationResponse.ALREADY_LOGGED, active_account.active_session
                )
                return None
            response = self.call_login(login, encoded)
            return self._save_account(login, response, self._LOGIN_REMOTE_ERRORS)

    def _account_response(
        self, login: str, response: OperationResponse, error_codes: set[int]
    ) -> OperationResponse:
        if response.code == OperationResponse.SUCCEED and isinstance(
            response.body, int
        ):
            account = Account(login)
            account.active_session = response.body
            account.init_data_storage(self.server_accounts_data)
            return OperationResponse(OperationResponse.SUCCEED, account)
        if response.code in error_codes:
            return response
        return OperationResponse(OperationResponse.INCORRECT_RESPONSE, response)

    def call_register(self, login: str, password: str) -> OperationResponse:
        response = self.server_auth_data.register(login, password)
        return self._account_response(login, response, self._REGISTER_REMOTE_ERRORS)

    def call_login(self, login: str, password: str) -> OperationResponse:
        response = self.server_auth_data.login(login, password)
        return self._account_response(login, response, self._LOGIN_REMOTE_ERRORS)

    def call_logout(self, account: Account) -> OperationResponse:
        session = account.get_active_session()
        if session is None:
            return OperationResponse(OperationResponse.NOT_LOGGED)
        response = self.server_auth_data.logout(account.get_login(), session)
        if (
            response.code == OperationResponse.SUCCEED
            or response.code in self._LOGOUT_REMOTE_ERRORS
        ):
            return response
        return OperationResponse(OperationResponse.INCORRECT_RESPONSE, response)

    def logout(self, account: Account | None) -> bool:
        if not account or not account.get_login():
            self._record(OperationResponse.NULL_ARGUMENT)
            return False
        login = account.get_login()
        with self.accounts_lock:
            active_account = self.active_accounts.get(login)
            if active_account is None:
                self._record(OperationResponse.NOT_LOGGED)
                return False
            response = self.call_logout(active_account)
            if response.code == OperationResponse.SUCCEED:
                del self.active_accounts[login]
                return True
            self._record_response(
                response,
                self._LOGOUT_REMOTE_ERRORS | {OperationResponse.INCORRECT_RESPONSE},
            )
            return False

    def register_exception(self, exception: OperationException) -> None:
        with self.exceptions_lock:
            self.exceptions_list.append(exception)

    def get_exceptions(self) -> list[OperationException]:
        with self.exceptions_lock:
            return list(self.exceptions_list)
