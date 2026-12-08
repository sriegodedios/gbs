from abc import ABC, abstractmethod


class IAuthorizationProvider(ABC):

    @abstractmethod
    def get_authorization_url(self, **kwargs):
        pass

    @abstractmethod
    def exchange_code(self, **kwargs):
        pass

    @abstractmethod
    def refresh_token(self, **kwargs):
        pass