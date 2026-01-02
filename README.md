# GitHub Archiver

A simple utility to consolidate multiple GitHub repositories into a single "archive" repository and optionally delete the originals.

## Prerequisites

*   **Python 3.6+**
*   **GitHub CLI (`gh`)**: Must be installed and authenticated.
    *   Installation: https://cli.github.com/
    *   Auth: `gh auth login`
    *   **Note**: To delete repositories, you need the `delete_repo` scope.
        *   Run: `gh auth refresh -h github.com -s delete_repo`

## Installation

1.  Clone this repository (or copy the script).
2.  Ensure you are in the directory containing `archive_manager.py`.

## Usage

### 1. Generate Repository List
First, run the script to fetch your repositories and generate a `repos.txt` file.

```bash
python archive_manager.py
```

### 2. Select Actions
Open `repos.txt` in a text editor. Mark repositories with one of the following tags:

*   `[ARCHIVE]`: Move the repository contents to your consolidated archive folder.
*   `[DELETE]`: Permanently delete the repository from GitHub.
*   `[KEEP]`: Do nothing (leave as is).

Example:
```text
[ARCHIVE] old-project
[DELETE] test-repo
[KEEP] current-project
```

### 3. Process Actions
Run the script with the `--process` flag to execute your choices.

```bash
python archive_manager.py --process
```

### Options

*   `--archive-name [NAME]`: Specify a custom name for the local archive folder (default: `archive`).
*   `--dry-run`: Preview what would happen without making any changes.
*   `--yes`: Skip all confirmation prompts (useful for scripts).
*   `--regenerate`: Force re-downloading the repository list (overwrites `repos.txt`).

## Example Workflow

```bash
# 1. Login
gh auth login

# 2. Get repos
python archive_manager.py

# 3. Edit repos.txt...

# 4. Preview changes
python archive_manager.py --process --dry-run

# 5. Execute
python archive_manager.py --process
```

## Push to GitHub
After archiving, your local archive folder is a git repository. You need to push it to GitHub manually:

```bash
cd archive
gh repo create my-user/archive --private --source=. --remote=origin
git push -u origin master
```
