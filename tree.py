import sys
from pathlib import Path

# Folders and files to exclude from the tree output
IGNORE_LIST = {
    "__pycache__",
    ".venv",
    "venv",
    "env",
    ".git",
    ".idea",
    ".vscode",
    ".pytest_cache",
    ".mypy_cache",
    "dist",
    "build",
    "print_tree.py"  # Excludes this script from output
}

def generate_tree(dir_path: Path, prefix: str = ""):
    # Get filtered list of files/directories
    contents = [
        path for path in dir_path.iterdir()
        if path.name not in IGNORE_LIST and not path.name.endswith(".pyc")
    ]
    
    # Sort: Directories first, then files alphabetically
    contents.sort(key=lambda p: (not p.is_dir(), p.name.lower()))
    
    pointers = ["├── "] * (len(contents) - 1) + ["└── "] if contents else []
    
    for pointer, path in zip(pointers, contents):
        print(f"{prefix}{pointer}{path.name}")
        if path.is_dir():
            extension = "│   " if pointer == "├── " else "    "
            generate_tree(path, prefix=prefix + extension)

if __name__ == "__main__":
    target_dir = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(".")
    print(f"\n📁 {target_dir.resolve().name}/")
    generate_tree(target_dir)