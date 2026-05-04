# CI workflow omitted from published repo

The repository was prepared with a GitHub Actions CI workflow during development, but the publishing token available for this run did not include the `workflow` scope required to push files under `.github/workflows/`.

Result: the public repository was published without the CI workflow file.
