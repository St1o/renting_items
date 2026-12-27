"""Generate local credentials without external services. Existing .env is never overwritten."""
import secrets
from pathlib import Path

root=Path(__file__).resolve().parent.parent
destination=root/".env"
if destination.exists():
    print(".env already exists. Open it to see POLKA_DEMO_PASSWORD.")
else:
    password=secrets.token_urlsafe(12)
    destination.write_text(
        "POSTGRES_PASSWORD="+secrets.token_hex(24)+"\n"+
        "DJANGO_SECRET_KEY="+secrets.token_urlsafe(50)+"\n"+
        "POLKA_DEMO_PASSWORD="+password+"\n",encoding="utf-8")
    print(".env created.")
    print("Demo logins: admin, owner, renter, renter2")
    print("Demo password: "+password)
print("Start: docker compose up --build")
print("Open: http://localhost:8080")
