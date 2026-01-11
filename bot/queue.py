"""Job queue for multi-user support."""

import asyncio
import logging
import uuid
from dataclasses import dataclass, field
from enum import Enum
from typing import Dict, Optional, Callable, Any
from datetime import datetime

logger = logging.getLogger(__name__)


class JobStatus(Enum):
    """Status of an analysis job."""
    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


@dataclass
class AnalysisJob:
    """Represents an analysis job in the queue."""
    id: str
    chat_id: int
    user_id: int
    folder_id: str
    folder_name: str
    status: JobStatus = JobStatus.PENDING
    created_at: datetime = field(default_factory=datetime.now)
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    error: Optional[str] = None
    result_xml_path: Optional[str] = None
    result_excel_path: Optional[str] = None

    @classmethod
    def create(cls, chat_id: int, user_id: int, folder_id: str, folder_name: str) -> "AnalysisJob":
        """Create a new job with generated ID."""
        return cls(
            id=str(uuid.uuid4())[:8],
            chat_id=chat_id,
            user_id=user_id,
            folder_id=folder_id,
            folder_name=folder_name,
        )


class JobQueue:
    """Async job queue for managing analysis requests."""

    def __init__(self, max_concurrent: int = 2):
        self._queue: asyncio.Queue[AnalysisJob] = asyncio.Queue()
        self._jobs: Dict[str, AnalysisJob] = {}
        self._running: Dict[str, AnalysisJob] = {}
        self._max_concurrent = max_concurrent
        self._processor: Optional[Callable] = None
        self._running_tasks: Dict[str, asyncio.Task] = {}
        self._shutdown = False

    def set_processor(self, processor: Callable[[AnalysisJob], Any]):
        """Set the job processor function."""
        self._processor = processor

    async def add_job(self, job: AnalysisJob) -> str:
        """Add a job to the queue."""
        self._jobs[job.id] = job
        await self._queue.put(job)
        logger.info(f"Job {job.id} added to queue for folder: {job.folder_name}")
        return job.id

    def get_job(self, job_id: str) -> Optional[AnalysisJob]:
        """Get job by ID."""
        return self._jobs.get(job_id)

    def get_user_jobs(self, user_id: int) -> list[AnalysisJob]:
        """Get all jobs for a user."""
        return [job for job in self._jobs.values() if job.user_id == user_id]

    def get_queue_position(self, job_id: str) -> int:
        """Get position in queue (0 = running or next)."""
        job = self._jobs.get(job_id)
        if not job or job.status != JobStatus.PENDING:
            return 0

        position = 0
        for other_job in self._jobs.values():
            if other_job.status == JobStatus.PENDING and other_job.created_at < job.created_at:
                position += 1
        return position

    async def cancel_job(self, job_id: str) -> bool:
        """Cancel a pending job."""
        job = self._jobs.get(job_id)
        if job and job.status == JobStatus.PENDING:
            job.status = JobStatus.CANCELLED
            logger.info(f"Job {job_id} cancelled")
            return True
        return False

    async def start_processing(self):
        """Start the job processing loop."""
        logger.info("Job queue processor started")
        while not self._shutdown:
            # Wait for available slot
            while len(self._running) >= self._max_concurrent:
                await asyncio.sleep(0.5)

            try:
                # Get next job with timeout
                job = await asyncio.wait_for(self._queue.get(), timeout=1.0)
            except asyncio.TimeoutError:
                continue

            if job.status == JobStatus.CANCELLED:
                self._queue.task_done()
                continue

            # Start processing
            job.status = JobStatus.RUNNING
            job.started_at = datetime.now()
            self._running[job.id] = job

            # Run in background
            task = asyncio.create_task(self._process_job(job))
            self._running_tasks[job.id] = task

    async def _process_job(self, job: AnalysisJob):
        """Process a single job."""
        try:
            if self._processor:
                await self._processor(job)
            job.status = JobStatus.COMPLETED
            job.completed_at = datetime.now()
            logger.info(f"Job {job.id} completed")
        except Exception as e:
            job.status = JobStatus.FAILED
            job.error = str(e)
            job.completed_at = datetime.now()
            logger.error(f"Job {job.id} failed: {e}")
        finally:
            self._running.pop(job.id, None)
            self._running_tasks.pop(job.id, None)
            self._queue.task_done()

    async def shutdown(self):
        """Gracefully shutdown the queue."""
        self._shutdown = True
        # Wait for running tasks
        if self._running_tasks:
            await asyncio.gather(*self._running_tasks.values(), return_exceptions=True)
        logger.info("Job queue shut down")
