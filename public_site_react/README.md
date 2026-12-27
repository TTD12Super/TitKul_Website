# TITKUL public website React app

This app is the React implementation for the public website. Sota's React admin and FastAPI backend are in `sota_admin/` and `sota_api/`. The public site uses its own FastAPI service and does not call Sota's authenticated admin endpoints.

## Development

```sh
npm install
npm run dev
```

The app listens on `127.0.0.1:3001`. The dedicated public API listens on `127.0.0.1:8102`.

## Asset sync

`npm run sync-assets` copies the existing public site CSS and media into this app's own `public/` tree. Source files under the legacy website remain unchanged.

## Current status

The route shell follows the public routes in `libraries/router.php`. Both `/` and `/trang-chu` have different existing home views and remain separate. Public content reads and form intake run through `public_site_api/`. That API uses the Sota MySQL/MariaDB schema directly for public read routes and writes contact and newsletter submissions into the legacy tables that Sota Inbox reads. On the local clone, the Public API now uses a separate least-privilege database account. Sota keeps its current account and permissions.

## Review checklist

| Slice | Routes | Implementation | Review state |
| --- | --- | --- | --- |
| Home views | `/`, `/trang-chu` | Separate landing-source and current-home React views | Both routes and their internal links return successfully. Home layouts and selected controls were checked in the prior browser review. |
| Product catalogue | `/san-pham` | Database-backed public list with product detail data | Route, live product data, internal links, and selected catalogue interactions were checked. |
| Product detail | `/san-pham?detail=website`, `/hdschool`, `/h2school`, `/miniapp` | Prototype fallbacks plus read-only database-backed product media and detail rows | Selected product details and galleries were checked. This audit did not repeat every full-scroll interaction. |
| News and case studies | `/tin-tuc`, article slugs, `/case-study`, case-study slugs | Database-backed list and detail pages | Route, article search result, internal links, and image availability were checked. Every detail interaction was not re-tested. |
| Services, projects, features, guides | `/dich-vu`, `/du-an`, `/tinh-nang-noi-bat`, `/huong-dan-su-dung` and detail slugs | Public route pages | Route and internal-link smoke checks passed. Full-page interaction review remains open. |
| Video and static pages | `/video`, `/gioi-thieu-titkul`, `/van-ban-phap-ly` | Public route pages | Route and internal-link smoke checks passed. Full-page interaction review remains open. |
| Contact and search | `/lien-he`, `/tim-kiem` | Contact intake and public search | Contact field validation was browser-tested without sending data. Search results and internal links were checked. |
| Orders and accounts | `/gio-hang`, login/member account routes | Empty-cart state | Cart persistence and checkout are not connected. Authenticated member flows were not tested. |
| QR forms and utility routes | `/phieu-dang-ky`, `/dang-ky-tap-huan`, `/sitemap.xml`, `/ngon-ngu`, unknown-route 404 | Registration and utility routes | QR routes and sitemap return successfully. No registration was submitted. `/ngon-ngu?lang=vi|en` saves a same-site language preference cookie and returns to a same-origin referrer. The cookie sets the document language and is passed to Public API reads. English database fields fall back to Vietnamese when empty. Most fixed React interface copy and some database content are still Vietnamese. An unrelated unknown path returns 404 as expected. |

Review gates remain open until the reviewer records a route, viewport, action, observed result, and any concrete defect. A 200 response alone does not count as a page pass.

The FastAPI media service mounts only the `news`, `photo`, `product`, and `seopage` image buckets. It rejects non-image extensions, dotfiles, backup/temp paths, traversal, and directory listings. The legacy `static` upload bucket is not referenced by public templates in this checkout. These controls have basic local HTTP probe coverage and remain subject to reviewer verification.

## Local validation

```sh
npm run typecheck
npm run build
```

The current local React server is served on `127.0.0.1:3001`; the public API runs on `127.0.0.1:8102`. Product and home page reads use public GET endpoints. Avoid posting contact, order, account, or QR-form data into the production-like database.
