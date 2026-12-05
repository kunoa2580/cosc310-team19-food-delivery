# Provenance

Tool used throughout these entries — ChatGPT / Codex (OpenAI).

## Milestone 1

### Test setup and debugging

AI helped explain pytest fixture errors, diagnose problems with test-data
isolation and temporary directories, and suggest debugging steps for
`conftest.py`. The team reviewed, tested, and validated the resulting changes.

### README formatting

AI helped format the test instructions, repository tree, headings, and code
blocks. The team checked the commands and structure against the repository.

### Frontend development

AI helped generate and edit the original frontend in `app/frontend/index.html`,
`app/frontend/styles.css`, and `app/frontend/app.js`. This work covered customer
and restaurant views, search and filtering, restaurant and menu management,
form handling, and API feedback. It also helped add the `/ui/` static mount in
`app/main.py` and remove the demo notice and prototype footer.

At M1, view selection was used for demo navigation. The review recorded 62
passing backend tests and HTTP checks for `/ui/`, JavaScript, and CSS.

### Requirements and documentation review

AI helped compare the M1 implementation, tests, architecture, and GitHub
workflow with the milestone instructions. It identified gaps in frontend
testing, OpenAPI documentation, data integrity, and submission evidence.
It helped draft user stories, describe implementation limits in the README,
and update this provenance record. The review used the existing tests and API
checks on temporary copies of the JSON data.

## Milestone 2

### Customer accounts and authorization (#79)

AI generated documentation for `feature/79-customer-auth`, helped generate and
check parts of the bearer-token authorization implementation, and assisted with
account and authorization debugging and tests. It also drafted child issues and
pull request evidence.

## Milestone 3

### Public account role selection

AI helped implement the public role selector, the shared registration endpoint,
and the associated tests.

### Report tests and backend cleanup

AI helped add tests for reports from saved orders and empty datasets. It
identified code smells and helped remove unused code and consolidate cart
lookups and service logic. The earlier audit recorded 284 passing tests, an
OpenAPI comparison, and a browser walkthrough from registration through
delivery and reporting.

### Workflow refactoring and sprint planning

AI suggested and applied refactors to organize checkout, delivery, cart,
reporting, and frontend handlers. It helped consolidate overlapping tests and
draft the M3 sprint plan.

### Restaurant order table and demo sign-in

AI helped add the restaurant-scoped order endpoint and management table,
reuse the existing status and delivery actions, and compare the demo credentials
with the active account data.
