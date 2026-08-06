# Apply 1Stream Facebook Multistream MVP

The ChatGPT GitHub App could read the repository, but GitHub returned HTTP 403 for branch creation because the App installation is not attached to `ariesanhthu/Khoinghiep-1Stream`.

## Apply on Windows PowerShell

From a clean local checkout of the repository:

```powershell
git switch main
git pull
git switch -c agent/facebook-multistream-mvp

# Extract this ZIP, then run from the extracted folder:
.\apply-overlay.ps1 -Repo "C:\path\to\Khoinghiep-1Stream"

cd C:\path\to\Khoinghiep-1Stream
git status
git add docs ai-service web
git commit -m "feat: add Facebook multi-Page livestream MVP"
git push -u origin agent/facebook-multistream-mvp
```

## Frontend environment

Create or update `web/.env`:

```env
VITE_FACEBOOK_GATEWAY_URL=http://localhost:8003
VITE_WORKSPACE_ID=demo
```

## Backend environment

```powershell
cd ai-service
Copy-Item .env.example .env
```

Fill all `FACEBOOK_GATEWAY_*` values. Generate a Fernet encryption key:

```powershell
python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
```

Start the gateway:

```powershell
docker compose up --build facebook-gateway
```

The Meta App must use this OAuth redirect URI in local development:

```text
http://localhost:8003/api/v1/facebook/oauth/callback
```

Set the current supported Graph API version and only the permissions actually approved for the Meta App. Do not place App Secret or Page access tokens in the frontend.
