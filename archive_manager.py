import subprocess
import json
import os
import shutil
import sys
import argparse

REPOS_FILE = "repos.txt"
TEMP_DIR = "temp_clone"

def run_command(command, cwd=None, check=True):
    """Runs a shell command and returns output."""
    try:
        result = subprocess.run(
            command, cwd=cwd, shell=True, check=check, capture_output=True, text=True
        )
        return result.stdout.strip()
    except subprocess.CalledProcessError as e:
        if check:
            print(f"Error running command: {command}")
            print(f"Error output: {e.stderr}")
        return None

def check_gh_auth():
    """Checks if gh CLI is authenticated."""
    print("Checking GitHub CLI authentication...")
    if run_command("gh auth status", check=False) is None:
        print("WARNING: Not authenticated with GitHub CLI. Automatic repo listing and deletion will not work.")
        print("Please run 'gh auth login' or ensure you have a valid token.")
        # We don't exit here to allow manual mode if user desires, though highly limited.

def get_repos():
    """Fetches list of repositories from GitHub."""
    print("Fetching repositories...")
    # Fetching name and url (htmlUrl equivalent for clone)
    output = run_command("gh repo list --limit 1000 --json name,url")
    if output:
        return json.loads(output)
    return []

def generate_repo_list(repos):
    """Generates the repos.txt file for user selection."""
    if os.path.exists(REPOS_FILE):
        print(f"{REPOS_FILE} already exists. Skipping generation to avoid overwriting.")
        return

    print(f"Generating {REPOS_FILE}...")
    with open(REPOS_FILE, "w") as f:
        f.write("# Repository Action List\n")
        f.write("# Instructions:\n")
        f.write("# - Mark repositories to ARCHIVE with '[ARCHIVE]' (Moves to archive repo)\n")
        f.write("# - Mark repositories to DELETE with '[DELETE]' (Permanently deletes)\n")
        f.write("# - Mark repositories to KEEP with '[KEEP]' (Leaves untouched)\n")
        f.write("# - Everything else will be ignored.\n")
        f.write("# Example: [ARCHIVE] my-old-project\n\n")
        
        if not repos:
             f.write("# GH Auth failed or no repos found. Please manually add your repos below, e.g.:\n")
             f.write("# [ARCHIVE] MinuteWinners\n")
        else:
            for repo in repos:
                # We store the full URL in comments or just rely on name lookup? 
                # For simplicity, we just list names. Cloning will try to verify name or URL.
                f.write(f"[ ] {repo['name']}\n")
    
    print(f"Done! Please edit {REPOS_FILE} and run this script again with --process.")

def parse_repo_list():
    """Parses the repos.txt file."""
    if not os.path.exists(REPOS_FILE):
        print(f"{REPOS_FILE} not found. Please run generation step first.")
        sys.exit(1)
        
    to_archive = []
    to_delete = []
    to_keep_as_is = []
    
    with open(REPOS_FILE, "r") as f:
        for line in f:
            line = line.strip()
            if line.startswith("#") or not line:
                continue
                
            if line.startswith("[ARCHIVE]"):
                parts = line.split(" ", 1)
                if len(parts) > 1:
                    to_archive.append(parts[1].strip())
            elif line.startswith("[KEEP]"):
                 # Explicit keep
                parts = line.split(" ", 1)
                if len(parts) > 1:
                    to_keep_as_is.append(parts[1].strip())
            elif line.startswith("[DELETE]"):
                parts = line.split(" ", 1)
                if len(parts) > 1:
                    to_delete.append(parts[1].strip())

    return to_archive, to_delete, to_keep_as_is

def setup_archive_repo(archive_name, yes=False):
    """Ensures the archive repository exists locally."""
    if not os.path.exists(archive_name):
        print(f"Archive directory '{archive_name}' does not exist.")
        if yes:
             choice = 'y'
        else:
             choice = input(f"Create new directory '{archive_name}'? (y/n): ")
        
        if choice.lower() == 'y':
            os.makedirs(archive_name)
            run_command("git init", cwd=archive_name)
            print("Initialized local git repo.")

def on_rm_error(func, path, exc_info):
    """Error handler for shutil.rmtree to fix Windows permissions."""
    os.chmod(path, 0o777)
    try:
       func(path)
    except Exception:
         pass 

def archive_repos(repo_names, archive_name, yes=False, dry_run=False):
    """Clones and moves repositories into the archive."""
    if not repo_names:
        return

    if dry_run:
        print("[DRY RUN] Would create/check archive directory.")
    else:
        setup_archive_repo(archive_name, yes)
    
    # We need to know the base owner for construction URL if not provided.
    # But usually 'gh repo clone' works with just name if it's yours.
    # However, 'git clone' needs full URL.
    # Let's try 'gh repo view --json url' to get URL if needed, or assume 'gh repo clone' works.
    # Actually, let's just use 'gh repo clone' as it's cleaner, fallback to git if needed.
    # For robustness, we will fetch the list of repos again mapping name->url if strictly necessary, 
    # but for now let's try assuming standard GH structure or using gh cli.
    
    for repo_name in repo_names:
        print(f"Processing archive for: {repo_name}")
        target_dir = os.path.join(archive_name, repo_name)
        
        if os.path.exists(target_dir):
            print(f"  Directory {target_dir} already exists. Skipping.")
            continue

        if dry_run:
            print(f"  [DRY RUN] Would clone {repo_name} and move to {target_dir}")
            continue

        # Clone to temp
        print(f"  Cloning {repo_name}...")
        if os.path.exists(TEMP_DIR):
            shutil.rmtree(TEMP_DIR, onerror=on_rm_error) 
            
        # Try gh repo clone first
        res = run_command(f"gh repo clone {repo_name} {TEMP_DIR}", check=False)
        if res is None:
            # Fallback for manual user entry if they put full url?
            # Or assume git@github.com:...
             print(f"  Failed to clone {repo_name}. Checking if it's a URL...")
             if "://" in repo_name or "@" in repo_name:
                 run_command(f"git clone {repo_name} {TEMP_DIR}")
             else:
                 print("  Could not determine clone URL. Skipping.")
                 continue
        
        if not os.path.exists(TEMP_DIR):
             print(f"  Failed to clone {repo_name}. Skipping.")
             continue

        # Move files
        print(f"  Moving files to {target_dir}...")
        shutil.copytree(TEMP_DIR, target_dir, ignore=shutil.ignore_patterns('.git'))
        
        # Cleanup temp
        shutil.rmtree(TEMP_DIR, onerror=on_rm_error)
        
    # Commit changes
    if not dry_run:
        print("Committing changes to archive repo...")
        run_command("git add .", cwd=archive_name)
        run_command('git commit -m "Archiving repositories"', cwd=archive_name)
        print(f"Archive update complete. Review {archive_name} and push when ready.")
    else:
        print("[DRY RUN] Would commit changes to archive repo.")

def delete_repos(repo_names, yes=False, dry_run=False):
    """Deletes repositories from GitHub."""
    if not repo_names:
        return
        
    print("\nWARNING: The following repositories will be PERMANENTLY DELETED from GitHub:")
    for name in repo_names:
        print(f" - {name}")
        
    if dry_run:
        print("[DRY RUN] Would prompt for deletion or auto-delete with --yes.")
        return

    if not yes:
        confirm = input("Type 'DELETE' to confirm this action: ")
        if confirm != "DELETE":
            print("Deletion cancelled.")
            return
    else:
        print("Proceeding with deletion due to --yes flag.")

    for repo_name in repo_names:
        print(f"Deleting {repo_name}...")
        res = run_command(f"gh repo delete {repo_name} --yes", check=False)
        if res is None:
            print(f"Failed to delete {repo_name}. Check permissions (delete_repo scope needed).")

def main():
    parser = argparse.ArgumentParser(description="GitHub Archiver Tool")
    parser.add_argument("--archive-name", default="archive", help="Name of the local archive repository directory")
    parser.add_argument("--process", action="store_true", help="Process the repos.txt file instead of generating it")
    parser.add_argument("--regenerate", action="store_true", help="Force regeneration of repos.txt")
    parser.add_argument("--yes", action="store_true", help="Skip confirmation prompts")
    parser.add_argument("--dry-run", action="store_true", help="Show what would happen without making changes")
    
    args = parser.parse_args()

    check_gh_auth()
    
    if args.regenerate or (not args.process and not os.path.exists(REPOS_FILE)):
        if os.path.exists(REPOS_FILE) and not args.regenerate:
            print(f"{REPOS_FILE} exists. Use --process to run actions or --regenerate to overwrite.")
        else:
            repos = get_repos()
            generate_repo_list(repos)
            
    elif args.process:
        to_archive, to_delete, to_keep_as_is = parse_repo_list()
        
        print("--- SUMMARY ---")
        print(f"Repositories to ARCHIVE (Move to '{args.archive_name}'): {len(to_archive)}")
        for r in to_archive: print(f"  + {r}")
        
        print(f"\nRepositories to DELETE (Permanently destroy): {len(to_delete)}")
        for r in to_delete: print(f"  - {r}")
        
        print(f"\nRepositories to KEEP AS IS (Startalone, untouched): {len(to_keep_as_is)}")
        for r in to_keep_as_is: print(f"  . {r}")
        print("---------------\n")
        
        if not args.yes and not args.dry_run:
            confirm = input("Do you want to proceed with these actions? (y/n): ")
            if confirm.lower() != 'y':
                print("Aborted.")
                sys.exit(0)
        elif args.yes and not args.dry_run:
             print("Proceeding automatically due to --yes flag.")
        
        if len(to_archive) > 0:
            archive_repos(to_archive, args.archive_name, args.yes, args.dry_run)
        
        if len(to_delete) > 0:
            delete_repos(to_delete, args.yes, args.dry_run)
            
        if len(to_archive) == 0 and len(to_delete) == 0:
            print("No active changes (Archive/Delete) found.")
    else:
        print(f"Please specify --process to execute actions defined in {REPOS_FILE}.")

if __name__ == "__main__":
    main()
