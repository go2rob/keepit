import click
import questionary
import sys
import os
import json
import shutil
import subprocess
import pyperclip
from pathlib import Path
import platformdirs
import platform

# Use platformdirs to determine the config location
CONFIG_DIR = Path(platformdirs.user_config_dir('keepit'))
CONFIG_PATH = CONFIG_DIR / 'config.json'
NEW_DIR_CHOICE = "[N] Create a new directory"

def view_config():
    """Displays the location and content of the configuration file."""
    if not CONFIG_PATH.exists():
        click.echo("Configuration file not found.")
        click.echo(f"Please run 'keepit --init' to create one.")
        sys.exit(1)
    
    click.echo(f"Configuration file location: {CONFIG_PATH}")
    with open(CONFIG_PATH, 'r') as f:
        config_data = json.load(f)
    click.echo("Contents:")
    click.echo(json.dumps(config_data, indent=2))
    sys.exit(0)

def check_clipboard_dependencies():
    """Checks for xclip/xsel on Linux and provides instructions if missing."""
    if sys.platform == 'linux':
        if not shutil.which('xclip') and not shutil.which('xsel'):
            click.echo(click.style(
                "Clipboard functionality requires 'xclip' or 'xsel'.\n"
                "Please install one of them to use the --clipboard feature. "
                "For example:\nsudo apt-get install xclip",
                fg='yellow'
            ))

def init_config():
    """Initializes the configuration directory and file."""
    click.echo("Initializing keepit configuration...")
    CONFIG_DIR.mkdir(parents=True, exist_ok=True)
    
    if CONFIG_PATH.exists():
        if not click.confirm(f"Configuration file already exists at {CONFIG_PATH}. Overwrite?", default=False):
            click.echo("Initialization cancelled.")
            sys.exit(0)

    path_input = questionary.text(
        "Enter the absolute path to your knowledge base root directory (optional):",
        instruction="You can leave this blank and edit the config file later."
    ).ask()

    knowledge_base_path = path_input if path_input else "/path/to/your/knowledge_base"
    
    config = {"knowledge_base_root": knowledge_base_path}
    with open(CONFIG_PATH, 'w') as f:
        json.dump(config, f, indent=2)
        
    click.echo(f"Configuration file created at: {CONFIG_PATH}")
    click.echo("Please edit this file to set your knowledge base path.")
    
    check_clipboard_dependencies()
    sys.exit(0)

def get_knowledge_base_root():
    """Loads the knowledge base root path from the config file."""
    if not CONFIG_PATH.exists():
        click.echo(f"Configuration file not found. Please run 'keepit --init' to create it.")
        sys.exit(1)
    
    with open(CONFIG_PATH, 'r') as f:
        config = json.load(f)
    
    knowledge_base_root_str = config.get("knowledge_base_root")
    if not knowledge_base_root_str or knowledge_base_root_str == "/path/to/your/knowledge_base":
        click.echo(f"Knowledge base root is not configured in {CONFIG_PATH}.")
        click.echo("Please edit the file or run 'keepit --init' to re-configure it.")
        sys.exit(1)

    knowledge_base_root = Path(knowledge_base_root_str)
    
    if not knowledge_base_root.is_dir():
        click.echo(f"The knowledge base root specified in {CONFIG_PATH} is not a valid directory.")
        sys.exit(1)
        
    return knowledge_base_root

def get_target_dir(knowledge_base_root):
    """Interactively asks the user to select or create a target directory."""
    ignore_dirs = {'.git', '__pycache__', '.vscode', '.idea'}
    choices = []

    # We walk the tree and explicitly ignore certain directories
    for root, dirs, files in os.walk(knowledge_base_root, topdown=True):
        # This is a special trick: modifying dirs in-place prevents os.walk from descending into them
        dirs[:] = [d for d in dirs if d not in ignore_dirs]
        
        for d in dirs:
            full_path = Path(root) / d
            choices.append(full_path.relative_to(knowledge_base_root))

    choices.sort()
    choices.insert(0, NEW_DIR_CHOICE)

    selected_path_str = questionary.select(
        "Select a destination directory (or create a new one):",
        choices=[str(c) for c in choices],
        instruction="Use arrow keys to navigate, 'Enter' to select."
    ).ask()

    if selected_path_str is None:
        sys.exit(0)

    if selected_path_str == NEW_DIR_CHOICE:
        new_dir_str = questionary.text(
            "Enter the name for the new directory (e.g., 'project/raw_data'):"
        ).ask()
        
        if not new_dir_str:
            click.echo("No directory name provided. Exiting.")
            sys.exit(1)
            
        target_dir = knowledge_base_root / new_dir_str
        target_dir.mkdir(parents=True, exist_ok=True)
        click.echo(f"Created new directory: {target_dir}")
    else:
        target_dir = knowledge_base_root / selected_path_str
        
    return target_dir

def is_git_repo(path):
    """Checks if a directory is a git repository."""
    return (path / '.git').is_dir()

def git_commit_and_push(file_path, commit_message, working_dir):
    """Adds, commits, and pushes a file to git."""
    try:
        subprocess.run(['git', 'add', str(file_path)], check=True, cwd=working_dir)
        subprocess.run(['git', 'commit', '-m', commit_message], check=True, cwd=working_dir)
        click.echo("Pushing to remote...")
        subprocess.run(['git', 'push'], check=True, cwd=working_dir)
        click.echo("Successfully committed and pushed changes.")
    except subprocess.CalledProcessError as e:
        click.echo(f"A git command failed: {e}")
        click.echo("Please check your git configuration and try again manually.")
    except FileNotFoundError:
        click.echo("Git command not found. Is git installed and in your PATH?")

def prompt_for_git_commit(file_path, knowledge_base_root):
    """Asks the user if they want to commit the changes, if in a git repo."""
    if not is_git_repo(knowledge_base_root):
        return

    do_commit = questionary.confirm(
        "Would you like to commit these changes to git?",
        default=False,
        auto_enter=False
    ).ask()

    if do_commit:
        commit_message = questionary.text("Enter the commit message:").ask()
        if commit_message:
            git_commit_and_push(file_path, commit_message, knowledge_base_root)
        else:
            click.echo("No commit message provided. Skipping commit.")

@click.command()
@click.argument('source', required=False)
@click.option('--clipboard', is_flag=True, help='Paste content from the clipboard.')
@click.option('--init', is_flag=True, help='Initialize configuration.')
@click.option('--config', is_flag=True, help='View current configuration.')
def cli(source, clipboard, init, config):
    """
    A tool to organize your knowledge base.

    Usage Examples:

    - Save a file or directory:
      keepit /path/to/your/file.csv

    - Save content from stdin:
      echo "my note" | keepit

    - Save content from the clipboard:
      keepit --clipboard
    """
    if init:
        init_config()
    if config:
        view_config()

    # If no arguments are provided, show the help message
    if not source and not clipboard and sys.stdin.isatty():
        click.echo(cli.get_help(click.Context(cli)))
        sys.exit(0)

    knowledge_base_root = get_knowledge_base_root()
    
    if not sys.stdin.isatty():
        piped_content = sys.stdin.read()
        if not piped_content:
            click.echo("Piped input was empty. Nothing to save.")
            sys.exit(0)

        # Re-open stdin to the terminal for interactive prompts
        try:
            if platform.system() == "Windows":
                sys.stdin = open('CON', 'r')
            else:
                sys.stdin = open('/dev/tty')
        except (OSError, FileNotFoundError):
            click.echo(click.style("Cannot ask for destination when piping data in this environment.", fg="red"))
            click.echo("Feature not supported in environments without a TTY (e.g., Git Bash on Windows).")
            sys.exit(1)
            
        target_dir = get_target_dir(knowledge_base_root)
        
        filename = questionary.text("Enter a filename for the piped content:").ask()
        if not filename:
            click.echo("No filename provided. Exiting.")
            sys.exit(1)
            
        file_path = target_dir / filename
        with open(file_path, 'w') as f:
            f.write(piped_content)
        click.echo(f"Saved piped content to: {file_path}")
        prompt_for_git_commit(file_path, knowledge_base_root)

    elif clipboard:
        check_clipboard_dependencies()
        clipboard_content = pyperclip.paste()
        if not clipboard_content:
            click.echo("Clipboard is empty. Nothing to save.")
            sys.exit(0)

        target_dir = get_target_dir(knowledge_base_root)
        
        filename = questionary.text("Enter a filename for the clipboard content:").ask()
        if not filename:
            click.echo("No filename provided. Exiting.")
            sys.exit(1)
            
        file_path = target_dir / filename
        with open(file_path, 'w') as f:
            f.write(clipboard_content)
        click.echo(f"Saved clipboard content to: {file_path}")
        prompt_for_git_commit(file_path, knowledge_base_root)

    elif source:
        source_path = Path(source).resolve()
        if not source_path.exists():
            click.echo(f"Error: The source file or directory does not exist: {source_path}")
            sys.exit(1)
            
        target_dir = get_target_dir(knowledge_base_root)
        destination_path = target_dir / source_path.name
        
        try:
            if source_path.is_dir():
                shutil.copytree(source_path, destination_path)
                click.echo(f"Copied directory to: {destination_path}")
            else:
                shutil.copy(source_path, destination_path)
                click.echo(f"Copied file to: {destination_path}")
            
            prompt_for_git_commit(destination_path, knowledge_base_root)

        except Exception as e:
            click.echo(f"Error copying {source_path}: {e}")
            sys.exit(1)

if __name__ == '__main__':
    cli()