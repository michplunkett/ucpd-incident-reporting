# UChicago Incident Page Reporter
This application makes use of scraped incidents from the UCPD Daily Incident Reports and displays them in a handful of ways.

## Pages
- `/thirty_day_map`: A map of the incidents from the last 30 days.
- `/hex_clusters`: A map of where violent, sexual assault and gender-based, and narcotic-related incidents cluster, for all seasons or one at a time.
- `/hourly_summation`: Incident counts by hour of the day, for all seasons or one at a time.
- `/yearly_summation`: The incident types that occurred at least 20 times in the last 365 days.
- `/yearly_table`: A searchable and filterable table of the incidents from the last 365 days.
- `/incidents/all`: A CSV download of all the incidents.

## Article(s) Citing this Project
- UChicago Police Department Incident Reporter: [Link](https://chicagomaroon.com/uchicago-police-department-incident-reporter/)
- The Maroon Launches UChicago Police Department Incident Reporter: [Link](https://chicagomaroon.com/41255/grey-city/the-maroon-launches-uchicago-police-department-incident-reporter/)

## Project Requirements
- Python version: `3.14` only (`requires-python = "==3.14.*"`; App Engine runtime `python314`)
- A recent version of `uv`
  - Download at: [link](https://docs.astral.sh/uv/).
- Google Cloud Platform [service account](https://cloud.google.com/iam/docs/service-account-overview) with location of the `service_account.json` file stored in the environment variable: `GOOGLE_APPLICATION_CREDENTIALS`
- Google Cloud Platform project ID stored in the environment variable: `GOOGLE_CLOUD_PROJECT`

## Instructions to Run the Project
1. Go into the base directory of the repository and run `make install`. It creates `.venv` and installs the dependencies in `uv.lock`.
2. Activate the environment with `source .venv/bin/activate`.
3. Use the `make run` command.

## Technical Notes
- Any modules should be added via the `uv add [module]` command.
  - Example: `uv add pre-commit`

## Standard Commands
- `make`: Runs `create-requirements` and `lint`, respectively.
- `make create-requirements`: Creates an up-to-date `requirements.txt` file from the versions locked in `uv.lock`. App Engine installs from it.
- `make deploy`: Deploys the application to Google App Engine.
- `make install`: Installs the dependencies into `.venv`.
- `make lint`: Runs `pre-commit` on the codebase.
- `make run`: Starts the `FastAPI` application.
- `make test`: Runs the tests with `pytest` and prints a coverage report.

## Deployment
A push to `main` runs the tests and, only if they pass, deploys the application to Google App Engine.

## Counting Visits
Visits to the deployed application are counted with [GoatCounter](https://www.goatcounter.com/) and shown at [michplunkett.goatcounter.com](https://michplunkett.goatcounter.com). The dashboard has the page views, and clicks on the home page's CSV link show up as the `csv-download` event.

The site code is set by `GOATCOUNTER_CODE` in `app.yaml`. No script is added to the pages when it is empty or unset, as when running locally with `make run`. If you deploy your own copy of this project, replace the code with yours.

- To keep your own visits out of the counts, open the site once with `#toggle-goatcounter` at the end of the URL.
- Views of pages embedded in an iframe on another site are counted too. The embedding site normally shows up as the referrer.
- Ad blockers can hide some visitors.
- Direct requests for the CSV file do not appear in GoatCounter, though App Engine's request logs still record them.

## Tests
The tests are in the `tests` directory and never connect to Google Cloud: the Datastore client is replaced with a fake one, so no credentials are needed to run them. Coverage settings are in `pyproject.toml`.
