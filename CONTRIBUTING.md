Rule 1
Never push directly to main.
Rule 2
Every feature gets a branch.
Rule 3
Every feature gets a Pull Request.
Rule 4
At least one teammate reviews the PR.
Rule 5
Don't merge code that doesn't build.
Rule 6
Don't commit secrets.
Never commit:
.env
API keys
AWS credentials
database passwords
Rule 7
Write meaningful commits.
Bad:
update
changes
final
asdf
Good:

feat: add document upload endpoint
fix: validate expired document dates
docs: update local setup instructions
