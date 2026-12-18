from rest_framework.exceptions import AuthenticationFailed
from rest_framework_simplejwt.authentication import JWTAuthentication


class RevocableJWTAuthentication(JWTAuthentication):
    """JWTAuthentication that honours the user's ``tokens_revoked_at`` marker.

    SimpleJWT only checks the blacklist for refresh tokens. Tokens minted by
    this project carry a microsecond-resolution ``iat_us`` claim so revoking
    sessions invalidates already-issued access tokens immediately, even within
    the same second as the revocation.
    """

    def get_user(self, validated_token):
        user = super().get_user(validated_token)
        revoked_at = getattr(user, "tokens_revoked_at", None)
        if revoked_at is not None:
            issued_us = validated_token.get("iat_us")
            if issued_us is None:
                iat = validated_token.get("iat")
                issued_us = int(iat) * 1_000_000 if iat is not None else 0
            revoked_us = int(revoked_at.timestamp() * 1_000_000)
            if int(issued_us) <= revoked_us:
                raise AuthenticationFailed(
                    "نشست منقضی شده است؛ دوباره وارد شوید.",
                    code="token_revoked",
                )
        return user
