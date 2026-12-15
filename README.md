# Lab 7 store, Lab 10 search, and Lab 11 accounts

Run in PowerShell:

```powershell
python -m venv .venv
./.venv/Scripts/python.exe -m pip install -r requirements.txt
./.venv/Scripts/python.exe manage.py migrate
./.venv/Scripts/python.exe manage.py seed_demo
./.venv/Scripts/python.exe manage.py runserver
```

Open http://127.0.0.1:8000/store/.

Use Products per page and Apply to choose 1 to 12 products per page (default 3).
The selection is remembered for your session and works with search, category,
and price filters. Changing this selection returns to the first results page.

Lab 10 adds `/store/search/?keyword=phone`, case-insensitive product name or
category search using `Q` and `icontains`, a Search Result heading, and a no-results
message. The Price range form filters by optional minimum and maximum prices
(inclusive). Search and price filters work together and persist across pagination.
Price filtering also works within a category. Existing `?q=` links still work.
The search box matches product names, descriptions, or category names. Searching
again keeps the current price range and selected category. Switching category
links clears the keyword and price range and resets pagination, while keeping
the products-per-page selection. You can then search within the chosen category.

Adding a product returns to the current results page and shows a confirmation.
Product images, names, and View details buttons open a separate product details
page at `/store/product/<id>/`. Descriptions appear on this page, are editable in
Django admin, and are searchable by keyword. Demo products include descriptions.
Adding to the cart from a details page keeps you on that page. The store and cart show stock still
available to add: product stock minus the quantity in your current cart. Adding
items decreases this counter; decreasing or removing cart items restores it.
At zero, Add to Cart is disabled. Product inventory is unchanged by cart actions.

In Django admin, open Products and upload the Main image alongside the description.
Each demo product includes two bundled Unsplash gallery photos, so its detail page
shows three images by default (the main image and two gallery views). Three
Additional product image rows are available for up to three more uploads, with
optional captions and display order. Photo credits and source pages are listed in
`static/images/items/gallery/SOURCES.md`. Details pages show selectable thumbnails;
hover over the large photo to zoom and move the pointer to inspect it. Tap or
use Enter/Space to toggle zoom on touchscreens or with a keyboard. Escape exits
zoom. Uploaded main photos also appear in store listings and the cart. Existing
demo photos remain available when no main photo has been uploaded.

Lab 11 adds `/accounts/register/`, `/accounts/signin/`, and POST-only
`/accounts/logout/`. Registration uses a single email-or-phone field,
a password, and matching password confirmation. The contact type is detected
automatically. Names, a photo, and the other contact details can be added or updated
after sign-in at `/accounts/profile/`, also linked as My profile in the header. Sign in using either saved email or phone number and the password (existing
Django usernames also work). Sign-in opens the profile unless a local `next`
destination is supplied. Phone numbers contain 7 to 15 digits; spaces, hyphens,
parentheses, and an optional leading + are accepted and normalized. Leading zeros
are preserved. Emails and phone numbers cannot be shared across accounts, and
profiles must keep at least one contact for sign-in. Password confirmation checks
matching passwords; this flow does not send email or SMS verification codes.
Passwords are validated and hashed. The header shows the signed-in user's name
or contact, photo when provided, My profile, and Logout. The guest cart survives sign-in.
Uploaded photos are saved under `media/photos/accounts/` and served by Django
in development. Account profiles can also be managed in Django admin.

Run checks:

```powershell
./.venv/Scripts/python.exe manage.py check
./.venv/Scripts/python.exe manage.py test
```

## Product reviews and ratings

Product detail pages include a 1–5 star review form and the product's review list.
Signed-in users can submit one review per product and edit their existing review;
guests see a sign-in link. Titles are limited to 100 characters and review text to
500 characters. Average rating and review count appear on the store cards and
product detail page. The `ReviewRating` table was added in migration
`store/migrations/0005_reviewrating.py`.
## Deploy to Render

The repository includes a Render Blueprint (`render.yaml`) for a Django web
service and PostgreSQL database. Push the project to a GitHub, GitLab, or
Bitbucket repository, then in Render choose **New → Blueprint** and connect that
repository. Render reads the Blueprint, installs the requirements, collects
static files, applies migrations, and starts Django with Gunicorn.

The Blueprint generates `SECRET_KEY` and sets `DEBUG=false`. Django reads the
database URL from `DATABASE_URL`, allows the service's `onrender.com` hostname,
and trusts its HTTPS origin for CSRF. For a manual web service, use
`./build.sh` as the build command and
`python -m gunicorn ecommerce.wsgi:application --bind 0.0.0.0:$PORT` as the
start command. Set `DATABASE_URL` to a Render PostgreSQL connection string,
`SECRET_KEY` to a private random value, and `DEBUG` to `false`.

After the first deploy, open the service's Shell and run
`python manage.py createsuperuser` to create the admin login. Uploaded profile
and product images are stored in `media/`. Render's default filesystem is
ephemeral, and this project serves uploaded media only in development. For
production uploads, configure object storage (recommended) or add a persistent
disk and a production media-serving layer; `MEDIA_ROOT` can be set to the disk's
mount path.
