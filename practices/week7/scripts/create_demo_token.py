import os

from app.auth import create_access_token

if __name__ == "__main__":
    token = create_access_token(
        user_id=os.getenv("DEMO_USER_ID", "pm_alpha"),
        role=os.getenv("DEMO_ROLE", "pm"),
        projects=[p.strip() for p in os.getenv("DEMO_PROJECTS", "ALPHA").split(",")],
        ttl_seconds=900,
    )
    print(token)
