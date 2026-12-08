from connector.interfaces.authorization import (
    IAuthorizationProvider,
)

from connector.services.oauth_state import (
    OAuthStateService,
)

from connector.utils.pkce import (
    generate_code_verifier,
    generate_code_challenge,
)



class AuthorizationService:

    def __init__(
        self,
        provider: IAuthorizationProvider,
        provider_name: str,
        state_service: OAuthStateService,
    ):
        self.provider = provider
        self.provider_name = provider_name
        self.state_service = state_service

    def authorize(
        self,
        *,
        user_id: str,
        session_key: str,
    ) -> str:

        code_verifier = generate_code_verifier()

        code_challenge = generate_code_challenge(
            code_verifier
        )

        state = self.state_service.create(
            provider=self.provider_name,
            user_id=user_id,
            session_key=session_key,
            code_verifier=code_verifier,
        )

        return self.provider.get_authorization_url(
            state=state,
            code_challenge=code_challenge,
        )

    def exchange_code(
        self,
        *,
        code: str,
        state: str,
        user_id: str,
        session_key: str,
    ) -> dict:

        data = self.state_service.consume(
            provider=self.provider_name,
            state=state,
            user_id=user_id,
            session_key=session_key,
        )

        return self.provider.exchange_code(
            code=code,
            code_verifier=data["code_verifier"],
        )

    def refresh_token(self, *, refresh_token: str):
        return self.provider.refresh_token(
            refresh_token=refresh_token
        )