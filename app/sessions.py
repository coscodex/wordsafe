import shutil
import tempfile
import uuid
from dataclasses import dataclass
from pathlib import Path


@dataclass
class AuditSession:
    session_id: str
    directory: Path
    filename: str
    file_type: str
    document_type: str
    forbidden_terms: list[str]
    source_path: Path


class SessionStore:
    def __init__(self) -> None:
        self.root = Path(tempfile.mkdtemp(prefix="word-safe-sessions-"))
        self.sessions: dict[str, AuditSession] = {}

    def create(
        self, content: bytes, filename: str, file_type: str, document_type: str,
        forbidden_terms: list[str],
    ) -> AuditSession:
        self.root.mkdir(parents=True, exist_ok=True)
        session_id = uuid.uuid4().hex
        directory = self.root / session_id
        directory.mkdir()
        source_path = directory / f"original.{file_type}"
        source_path.write_bytes(content)
        session = AuditSession(
            session_id, directory, filename, file_type, document_type,
            forbidden_terms, source_path,
        )
        self.sessions[session_id] = session
        return session

    def get(self, session_id: str) -> AuditSession:
        session = self.sessions.get(session_id)
        if session is None:
            raise KeyError("This audit session has expired or does not exist.")
        return session

    def discard(self, session_id: str) -> None:
        session = self.sessions.get(session_id)
        if session:
            shutil.rmtree(session.directory)
            del self.sessions[session_id]

    def close(self) -> None:
        if self.root.exists():
            shutil.rmtree(self.root)
        self.sessions.clear()


sessions = SessionStore()
