"""Checkpoint Manager - Persistent state snapshots for crash recovery."""

from __future__ import annotations

import asyncio
import json
import pickle
import time
import hashlib
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional
from pathlib import Path

from packages.shared.types import ExecutionPlan, ExecutionStep, StepStatus


@dataclass
class Checkpoint:
    """Single checkpoint snapshot."""
    plan_id: str
    step_index: int
    plan_state: Dict[str, Any]  # Serialized plan
    step_outputs: Dict[str, Any]
    timestamp: float = field(default_factory=time.time)
    checksum: str = ""

    def __post_init__(self):
        if not self.checksum:
            self.checksum = self._compute_checksum()

    def _compute_checksum(self) -> str:
        content = f"{self.plan_id}{self.step_index}{json.dumps(self.plan_state, sort_keys=True)}"
        return hashlib.sha256(content.encode()).hexdigest()[:16]

    def verify(self) -> bool:
        return self.checksum == self._compute_checksum()


class CheckpointManager:
    """Manages checkpoints for execution plans."""

    def __init__(
        self,
        storage_dir: str = "./checkpoints",
        max_checkpoints_per_plan: int = 10,
        checkpoint_interval: int = 3,  # Checkpoint every N steps
        enable_auto_checkpoint: bool = True,
    ):
        self.storage_dir = Path(storage_dir)
        self.storage_dir.mkdir(parents=True, exist_ok=True)
        self.max_checkpoints_per_plan = max_checkpoints_per_plan
        self.checkpoint_interval = checkpoint_interval
        self.enable_auto_checkpoint = enable_auto_checkpoint

        self._checkpoints: Dict[str, List[Checkpoint]] = {}
        self._lock = asyncio.Lock()

    async def save_checkpoint(
        self,
        plan: ExecutionPlan,
        completed_step_index: int,
        step_outputs: Dict[str, Any],
    ) -> Optional[Checkpoint]:
        """Save a checkpoint for the plan."""
        if not self.enable_auto_checkpoint:
            return None

        # Only checkpoint at intervals
        if completed_step_index % self.checkpoint_interval != 0:
            return None

        async with self._lock:
            # Serialize plan state
            plan_state = {
                "id": plan.id,
                "objective": plan.objective,
                "steps": [
                    {
                        "id": s.id,
                        "tool": s.tool,
                        "description": s.description,
                        "input": s.input,
                        "depends_on": s.depends_on,
                        "status": s.status.value,
                        "retry_count": s.retry_count,
                        "max_retries": s.max_retries,
                        "timeout_seconds": s.timeout_seconds,
                        "requires_approval": s.requires_approval,
                        "parallel_group": s.parallel_group,
                    }
                    for s in plan.steps
                ],
                "state": plan.state.value,
                "mode": plan.mode.value,
                "priority": plan.priority,
                "metadata": plan.metadata,
                "context": plan.context,
            }

            checkpoint = Checkpoint(
                plan_id=plan.id,
                step_index=completed_step_index,
                plan_state=plan_state,
                step_outputs=step_outputs,
            )

            # Store in memory
            if plan.id not in self._checkpoints:
                self._checkpoints[plan.id] = []
            self._checkpoints[plan.id].append(checkpoint)

            # Limit checkpoints per plan
            if len(self._checkpoints[plan.id]) > self.max_checkpoints_per_plan:
                self._checkpoints[plan.id] = self._checkpoints[plan.id][-self.max_checkpoints_per_plan:]

            # Persist to disk
            await self._persist_checkpoint(checkpoint)

            return checkpoint

    async def _persist_checkpoint(self, checkpoint: Checkpoint):
        """Persist checkpoint to disk."""
        filename = self.storage_dir / f"{checkpoint.plan_id}_{checkpoint.step_index}_{checkpoint.timestamp}.cp"
        try:
            data = {
                "plan_id": checkpoint.plan_id,
                "step_index": checkpoint.step_index,
                "plan_state": checkpoint.plan_state,
                "step_outputs": checkpoint.step_outputs,
                "timestamp": checkpoint.timestamp,
                "checksum": checkpoint.checksum,
            }
            # Use JSON for readability, pickle for complex objects
            with open(filename, "w") as f:
                json.dump(data, f)
        except Exception:
            pass  # Non-critical, don't fail execution

    async def restore(self, plan_id: str) -> Optional[ExecutionPlan]:
        """Restore plan from latest checkpoint."""
        async with self._lock:
            checkpoints = self._checkpoints.get(plan_id, [])

            # Also try loading from disk
            disk_checkpoints = await self._load_checkpoints_from_disk(plan_id)
            checkpoints.extend(disk_checkpoints)

            if not checkpoints:
                return None

            # Get latest valid checkpoint
            for cp in sorted(checkpoints, key=lambda c: c.timestamp, reverse=True):
                if cp.verify() and cp.plan_id == plan_id:
                    try:
                        return self._deserialize_plan(cp.plan_state)
                    except Exception:
                        continue

            return None

    async def _load_checkpoints_from_disk(self, plan_id: str) -> List[Checkpoint]:
        """Load checkpoints from disk."""
        checkpoints = []
        try:
            for filename in self.storage_dir.glob(f"{plan_id}_*.cp"):
                try:
                    with open(filename, "r") as f:
                        data = json.load(f)
                    cp = Checkpoint(
                        plan_id=data["plan_id"],
                        step_index=data["step_index"],
                        plan_state=data["plan_state"],
                        step_outputs=data["step_outputs"],
                        timestamp=data["timestamp"],
                        checksum=data["checksum"],
                    )
                    if cp.verify():
                        checkpoints.append(cp)
                except Exception:
                    continue
        except Exception:
            pass
        return checkpoints

    def _deserialize_plan(self, plan_state: Dict) -> ExecutionPlan:
        """Deserialize plan from checkpoint state."""
        from packages.shared.types import ExecutionPlan, ExecutionStep, StepStatus, ExecutionMode, AgentState

        steps = [
            ExecutionStep(
                id=s["id"],
                tool=s["tool"],
                description=s["description"],
                input=s["input"],
                depends_on=s["depends_on"],
                status=StepStatus(s["status"]),
                retry_count=s.get("retry_count", 0),
                max_retries=s.get("max_retries", 2),
                timeout_seconds=s.get("timeout_seconds", 30),
                requires_approval=s.get("requires_approval", False),
                parallel_group=s.get("parallel_group"),
            )
            for s in plan_state["steps"]
        ]

        plan = ExecutionPlan(
            id=plan_state["id"],
            objective=plan_state["objective"],
            steps=steps,
            state=AgentState(plan_state["state"]),
            mode=ExecutionMode(plan_state["mode"]),
            priority=plan_state.get("priority", 0),
            metadata=plan_state.get("metadata", {}),
            context=plan_state.get("context", {}),
        )

        return plan

    async def list_checkpoints(self, plan_id: str) -> List[Dict[str, Any]]:
        """List all checkpoints for a plan."""
        checkpoints = self._checkpoints.get(plan_id, [])
        disk_cps = await self._load_checkpoints_from_disk(plan_id)
        all_cps = checkpoints + disk_cps

        return [
            {
                "plan_id": cp.plan_id,
                "step_index": cp.step_index,
                "timestamp": cp.timestamp,
                "checksum": cp.checksum,
                "verified": cp.verify(),
            }
            for cp in sorted(all_cps, key=lambda c: c.timestamp, reverse=True)
        ]

    async def delete_checkpoints(self, plan_id: str, keep_latest: int = 1):
        """Delete old checkpoints, keeping N latest."""
        async with self._lock:
            checkpoints = self._checkpoints.get(plan_id, [])
            if len(checkpoints) <= keep_latest:
                return

            to_delete = checkpoints[:-keep_latest]
            self._checkpoints[plan_id] = checkpoints[-keep_latest:]

            # Delete from disk
            for cp in to_delete:
                try:
                    for filename in self.storage_dir.glob(f"{cp.plan_id}_{cp.step_index}_{cp.timestamp}.cp"):
                        filename.unlink()
                except Exception:
                    pass

    async def cleanup_old_checkpoints(self, max_age_seconds: int = 86400 * 7):  # 7 days
        """Clean up checkpoints older than max_age."""
        cutoff = time.time() - max_age_seconds

        for plan_id in list(self._checkpoints.keys()):
            checkpoints = self._checkpoints[plan_id]
            valid = [cp for cp in checkpoints if cp.timestamp > cutoff]

            if len(valid) != len(checkpoints):
                self._checkpoints[plan_id] = valid

            # Clean disk
            try:
                for filename in self.storage_dir.glob(f"{plan_id}_*.cp"):
                    # Check age from filename or mtime
                    if filename.stat().st_mtime < cutoff:
                        filename.unlink()
            except Exception:
                pass


async def create_checkpoint_manager(
    storage_dir: str = "./checkpoints",
    max_checkpoints_per_plan: int = 10,
    checkpoint_interval: int = 3,
) -> CheckpointManager:
    """Factory function."""
    return CheckpointManager(
        storage_dir=storage_dir,
        max_checkpoints_per_plan=max_checkpoints_per_plan,
        checkpoint_interval=checkpoint_interval,
    )