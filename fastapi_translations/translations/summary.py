import fnmatch
import os
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from pydantic import BaseModel, computed_field
from rich.progress import Progress, TaskID

from ..git import FastAPIGitDocs
from .document import Document

base_docs_path = Path("docs")
"""The base path for FastAPI documentation."""

en_docs_path = Path("docs/en")
"""The base path for FastAPI english documentation;"""

restricted_list = [
    "*reference/*",
    "*release-notes.md",
    "*fastapi-people.md",
    "*external-links.md",
    "*newsletter.md",
    "*management-tasks.md",
    "*management.md",
    "*contributing.md",
]
"""list[str]: Restricted files and/or folders.

FastAPI docs states that not all documents should be translated.
You can find the reference in `Contributing`_.

.. _Contributing: https://fastapi.tiangolo.com/contributing/#dont-translate-these-pages
"""


import fnmatch
import os
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from pydantic import BaseModel, computed_field
from rich.progress import Progress, TaskID

from ..git import FastAPIGitDocs
from .document import Document

base_docs_path = Path("docs")
"""The base path for FastAPI documentation."""

en_docs_path = Path("docs/en")
"""The base path for FastAPI english documentation;"""

restricted_list = [
    "*reference/*",
    "*release-notes.md",
    "*fastapi-people.md",
    "*external-links.md",
    "*newsletter.md",
    "*management-tasks.md",
    "*management.md",
    "*contributing.md",
]
"""list[str]: Restricted files and/or folders.

FastAPI docs states that not all documents should be translated.
You can find the reference in `Contributing`_.

.. _Contributing: https://fastapi.tiangolo.com/contributing/#dont-translate-these-pages
"""


class Summary(BaseModel):
    lang: str
    files_analyzed: int = 0
    files_translated: int = 0
    files_outdated: int = 0
    files_missing_translation: int = 0
    files: list[Document] = []

    @computed_field
    @property
    def percentage_translated(self) ->float:
        """Calculates the percentage of translated files."""
        if self.files_analyzed == 0:
            return 0.0
        return (self.files_translated / self.files_analyzed) * 100

    @computed_field
    @property
    def percentage_missing_translation(self) ->float:
        """Calculates the percentage of files with missing translations."""
        if self.files_analyzed == 0:
            return 0.0
        return (self.files_missing_translation / self.files_analyzed) * 100

    @computed_field
    @property
    def percentage_outdated_translation(self) ->float:
        """Calculates the percentage of files with outdated translations."""
        if self.files_analyzed == 0:
            return 0.0
        return (self.files_outdated / self.files_analyzed) * 100

    def generate(self) ->None:
        """Generates the summary by analyzing all relevant documentation files."""
        all_en_files = [
            str(f) for f in en_docs_path.rglob("*.md") if f.is_file()
        ]
        
        git = FastAPIGitDocs()
        with Progress() as progress:
            task = progress.add_task(
                f"[green]Analyzing {self.lang} documentation...", total=len(all_en_files)
            )
            # Process files in parallel for performance
            with ThreadPoolExecutor() as executor:
                for file_path in all_en_files:
                    executor.submit(self.process_file, git, en_docs_path.as_posix(), [file_path], progress, task)

    def process_file(self, git: FastAPIGitDocs, root_dir: str, files: list[
        str], progress: Progress, task: TaskID) ->None:
        """Processes a single file to determine its translation status."""
        file = files[0]
        relative_path = os.path.relpath(file, root_dir)

        if self.file_in_reserved_list(relative_path):
            progress.advance(task)
            return

        doc = Document(lang=self.lang, git=git, path=file)
        self.append_document(doc)
        progress.advance(task)

    def file_in_reserved_list(self, file: str) ->bool:
        """Checks if a file is in the restricted list and should not be processed."""
        for pattern in restricted_list:
            if fnmatch.fnmatch(file, pattern):
                return True
        return False

    def append_document(self, doc: Document) ->None:
        """Appends a document to the summary and updates counters."""
        self.files.append(doc)
        self.files_analyzed += 1
        if doc.status == "translated":
            self.files_translated += 1
        elif doc.status == "outdated":
            self.files_outdated += 1
        elif doc.status == "missing_translation":
            self.files_missing_translation += 1

    def first_outdated_files(self, lenght: int=10) ->list[Document]:
        """Returns a list of the first 'lenght' most recently modified outdated files."""
        outdated_files = [
            doc for doc in self.files if doc.status == "outdated"
        ]
        # Sort by the English file's modification date, newest first
        outdated_files.sort(key=lambda x: x.en_file_mod_date, reverse=True)
        return outdated_files[:lenght]

    def first_missing_translation_files(self, lenght: int=10) ->list[Document]:
        """Returns a list of the first 'lenght' most recently modified files missing translations."""
        missing_files = [
            doc for doc in self.files if doc.status == "missing_translation"
        ]
        # Sort by the English file's modification date, newest first
        missing_files.sort(key=lambda x: x.en_file_mod_date, reverse=True)
        return missing_files[:lenght]
