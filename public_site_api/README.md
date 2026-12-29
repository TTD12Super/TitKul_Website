# TITKUL public website API

This is a FastAPI service for the public website. It is a separate process from `sota_api` and does not call Sota's authenticated admin endpoints. It connects directly to the same MySQL/MariaDB schema and legacy tables used by Sota. Configure it separately with `PUBLIC_DB_*` values. In the current local setup, those values match Sota's database connection settings.

Security note: Public API and Sota use the same local schema and data. The local Public API now connects as `titkul_public_api`, which has `SELECT` on the public content tables and config view, `INSERT` on the contact and newsletter intake tables, and scoped visit/online telemetry grants on `table_counter` and `table_user_online`. Sota keeps its existing `sota_local_app` account and its existing schema-wide privileges. The remote production database was not changed and still needs its own admin-reviewed provisioning before deployment.

The least-privilege setup is automated by `scripts/provision_public_db_account.py`. Run it with `PUBLIC_DB_ADMIN_HOST`, `PUBLIC_DB_ADMIN_PORT`, `PUBLIC_DB_ADMIN_NAME`, `PUBLIC_DB_ADMIN_USER`, and `PUBLIC_DB_ADMIN_PASSWORD` supplied only in the local shell environment. The script requires the administrator connection to match the existing Public API host, port, and schema. It creates the restricted account, a view exposing only the public hotline and Zalo fields, and the required grants. An existing config view keeps its current definer. When creating the view for the first time, set `PUBLIC_DB_VIEW_DEFINER_USER` and `PUBLIC_DB_VIEW_DEFINER_HOST` if the current API account and default host do not match an existing database account. The script updates `public_site_api/.env` with owner-only permissions without printing the generated password. The local clone has been provisioned and both services were checked against their intended local accounts. Before production deployment, repeat this process on the production database with approved credentials and verify its grants.

Public API language reads accept `lang=vi` and `lang=en`. English product, article, gallery, photo, static-page, video, and search fields fall back to their Vietnamese columns when the English value is empty. This keeps public content readable while English translations remain incomplete.

## Development

```sh
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
# Set the public database values in .env
uvicorn app:app --reload --host 127.0.0.1 --port 8102
```

Until `PUBLIC_DB_*` is configured, the health route remains available and content routes return HTTP 503. The service does not read Sota's environment file at startup.

To import legacy `DB_*` settings into `public_site_api/.env`, run `python3 scripts/import_public_db_config.py` from this folder. The utility is Python and reads the project-root `.env` plus process environment variables, with process values taking precedence. It refuses to replace an existing API environment file unless `--force` is passed. Back up the current file before using `--force`. The importer prints no secret values and writes the target with owner-only permissions.

Public read routes currently cover home, products, product galleries and detail rows, articles, static pages, videos and search. Product capabilities, highlights, benefits, and guides use read-only queries matching `sources/product.php`. Contact intake is implemented against the legacy `contact` table fields used by `sources/contact.php`.

QR registration intake is available at `POST /api/public/registration` and `POST /api/public/training-registration`. Both endpoints validate request fields, apply a per-client rate limit, honor the `website` honeypot, escape stored text and insert the field mapping used by the legacy `newsletter` handlers. Mail notifications are best-effort. To enable them, set `PUBLIC_SMTP_HOST`, `PUBLIC_SMTP_SENDER`, and `PUBLIC_ADMIN_EMAIL`, plus authentication and TLS settings as required by the mail service. If those values are absent, submissions still save successfully and return success without sending mail. Do not use live submission requests as QA probes because they create newsletter rows.

The `/gio-hang` React route currently presents the empty-cart state. Browser sessions and checkout writes have not been connected to FastAPI.

Only public image files under `upload/news`, `upload/photo`, `upload/product`, and `upload/seopage` are mounted. HDSD PDF documents are streamed through `/api/public/guides/{slug}/files/{filename}` only when the file is attached to a published `huong-dan` article and exists under `upload/news`. Article detail records include `file_available` for HDSD attachments so the public site can omit missing downloads. Other document extensions, unreferenced files, dotfiles, temporary or backup paths, and path traversal are rejected. The local database clone has 13 guide PDF attachment names, but the matching PDF files are not present in its upload folder. The legacy `upload/static` directory is not referenced by a public template in this checkout.
