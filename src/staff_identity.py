"""Normalize JWT claims verified by the API Gateway authorizer."""


def principal(event):
    claims = event.get("requestContext", {}).get("authorizer", {}).get("jwt", {}).get("claims", {})
    if claims.get("token_use") != "id" or not claims.get("sub"):
        return None, set()
    groups = claims.get("cognito:groups", [])
    if isinstance(groups, str):
        groups = groups.strip("[]").replace('"', "").replace("'", "").replace(",", " ").split()
    return claims, set(groups) if isinstance(groups, list) else set()
