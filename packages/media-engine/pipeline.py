"""Media Pipeline - Orchestrate complex media processing workflows."""

from __future__ import annotations

import asyncio
import logging
import json
import hashlib
import os
import tempfile
import shutil
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional, Union, Callable, Awaitable, List
from datetime import datetime
from enum import Enum
from abc import ABC, abstractmethod

from .processor import MediaProcessor, MediaProcessorBase
from .photo import PhotoEditor, PhotoEditor
from .video import VideoEditor
from .audio import AudioProcessor

logger = logging.getLogger(__name__)


class PipelineStepType(Enum):
    """Types of pipeline steps."""
    LOAD = "load"
    TRANSFORM = "transform"
    PROCESS = "process"
    SAVE = "save"
    NOTIFY = "notify"
    CONDITION = "condition"
    BRANCH = "branch"
    MERGE = "merge"
    PARALLEL = "parallel"


@dataclass
class PipelineStep:
    """Single step in a media processing pipeline."""
    id: str
    type: PipelineStepType
    name: str
    config: Dict[str, Any] = field(default_factory=dict)
    depends_on: List[str] = field(default_factory=list)
    condition: Optional[str] = None  # Python expression for conditional execution
    on_success: Optional[str] = None  # Next step on success
    on_failure: Optional[str] = None  # Next step on failure
    retry_count: int = 0
    max_retries: int = 3
    timeout_seconds: int = 300
    enabled: bool = True


@dataclass
class PipelineExecutionContext:
    """Context passed between pipeline steps."""
    input_data: Dict[str, Any] = field(default_factory=dict)
    variables: Dict[str, Any] = field(default_factory=dict)
    outputs: Dict[str, Any] = field(default_factory=dict)
    artifacts: List[Dict] = field(default_factory=list)
    errors: List[str] = field(default_factory=list)
    start_time: datetime = field(default_factory=datetime.now)
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class PipelineDefinition:
    """Complete pipeline definition."""
    id: str
    name: str
    description: str = ""
    version: str = "1.0"
    steps: List[PipelineStep] = field(default_factory=list)
    variables: Dict[str, Any] = field(default_factory=dict)
    triggers: List[Dict] = field(default_factory=list)  # Schedule, webhook, etc.
    created_at: datetime = field(default_factory=datetime.now)
    updated_at: datetime = field(default_factory=datetime.now)
    tags: List[str] = field(default_factory=list)


class PipelineExecutionContext:
    """Runtime context for pipeline execution."""

    def __init__(self, definition: PipelineDefinition, input_data: Dict[str, Any]):
        self.definition = definition
        self.context = PipelineExecutionContext(
            input_data=input_data,
            variables={},
            outputs={},
            artifacts=[],
            errors=[],
            start_time=datetime.now(),
        )
        self._completed_steps: Set[str] = set()
        self._failed_steps: Set[str] = set()

    def get_step_input(self, step: PipelineStep) -> Dict[str, Any]:
        """Resolve step inputs from context."""
        inputs = {}
        for dep_id in step.depends_on:
            if dep_id in self.context.outputs:
                inputs[dep_id] = self.context.outputs[dep_id]
        return inputs

    def set_step_output(self, step_id: str, output: Any):
        self.context.outputs[step_id] = output

    def get_variable(self, name: str, default: Any = None) -> Any:
        return self.context.variables.get(name, default)

    def set_variable(self, name: str, value: Any):
        self.context.variables[name] = value

    def add_artifact(self, artifact: Dict):
        self.context.artifacts.append(artifact)

    def add_error(self, error: str):
        self.context.errors.append(error)

    def mark_completed(self, step_id: str):
        self._completed_steps.add(step_id)

    def mark_failed(self, step_id: str):
        self._failed_steps.add(step_id)

    def is_completed(self, step_id: str) -> bool:
        return step_id in self._completed_steps

    def is_failed(self, step_id: str) -> bool:
        return step_id in self._failed_steps


class MediaPipeline:
    """Orchestrates complex media processing pipelines."""

    def __init__(
        self,
        photo_editor: Optional[PhotoEditor] = None,
        video_editor: Optional[VideoEditor] = None,
        audio_processor: Optional[AudioProcessor] = None,
    ):
        self.photo_editor = photo_editor or PhotoEditor()
        self.video_editor = video_editor or VideoEditor()
        self.audio_processor = audio_processor or AudioProcessor()
        self._pipelines: Dict[str, PipelineDefinition] = {}
        self._running_pipelines: Dict[str, asyncio.Task] = {}

    def register_pipeline(self, pipeline: PipelineDefinition):
        """Register a pipeline definition."""
        self._pipelines[pipeline.id] = pipeline

    def get_pipeline(self, pipeline_id: str) -> Optional[PipelineDefinition]:
        return self._pipelines.get(pipeline_id)

    def list_pipelines(self) -> List[PipelineDefinition]:
        return list(self._pipelines.values())

    async def execute(
        self,
        pipeline_id: str,
        input_data: Dict[str, Any],
        variables: Optional[Dict] = None,
    ) -> Dict[str, Any]:
        """Execute a pipeline with given input data."""
        pipeline = self._pipelines.get(pipeline_id)
        if not pipeline:
            raise ValueError(f"Pipeline not found: {pipeline_id}")

        # Create execution context
        context = PipelineExecutionContext(
            input_data=input_data or {},
            variables={},
            outputs={},
            artifacts=[],
            errors=[],
            start_time=datetime.now(),
        )

        if variables:
            for k, v in variables.items():
                self._set_variable(context, k, v)

        # Execute steps in topological order
        executed = set()
        results = {}

        while True:
            # Find next executable step
            ready_steps = self._get_ready_steps(pipeline, executed)
            if not ready_steps:
                break

            # Execute ready steps in parallel
            tasks = []
            for step in ready_steps:
                task = asyncio.create_task(self._execute_step(step, pipeline, context))
                tasks.append(task)

            results = await asyncio.gather(*tasks, return_exceptions=True)

            for i, step in enumerate(ready_steps):
                if isinstance(tasks[step.id], Exception):
                    logger.error(f"Step {step.id} failed: {tasks[step.id]}")
                    # Handle failure - check if there's a failure handler
                    pass

        return {"success": True, "results": results}

    async def _execute_step(
        self,
        step: PipelineStep,
        pipeline: PipelineDefinition,
        context: PipelineExecutionContext,
    ):
        """Execute a single pipeline step."""
        step_id = step.id

        # Check condition
        if step.condition and not self._evaluate_condition(step.condition, context):
            logger.info(f"Step {step.id} skipped due to condition")
            return

        # Get step inputs
        inputs = self._get_step_inputs(step, context)

        # Execute based on step type
        try:
            if step.type == PipelineStepType.LOAD:
                result = await self._execute_load(step, context)
            elif step.type == PipelineStepType.TRANSFORM:
                result = await self._execute_transform(step, context)
            elif step.type == PipelineStepType.PROCESS:
                result = await self._execute_process(step, context)
            elif step.type == PipelineStepType.SAVE:
                result = await self._execute_save(step, context)
            elif step.type == PipelineStepType.CONDITION:
                result = await self._execute_condition(step, context)
            elif step.type == PipelineStepType.BRANCH:
                result = await self._execute_branch(step, context)
            elif step.type == PipelineStepType.MERGE:
                result = await self._execute_merge(step, context)
            elif step.type == PipelineStepType.PARALLEL:
                result = await self._execute_parallel(step, context)
            else:
                raise ValueError(f"Unknown step type: {step.type}")

            return result

        except Exception as e:
            logger.error(f"Step {step.id} failed: {e}")
            raise

    def _evaluate_condition(self, condition: str, context: PipelineExecutionContext) -> bool:
        """Evaluate a condition expression."""
        try:
            # Simple expression evaluation - in production use a safe eval
            local_vars = {**context.variables, **context.outputs}
            return eval(condition, {"__builtins__": {}}, local_vars)
        except Exception:
            return False

    async def _execute_load(self, step: PipelineStep, context: PipelineExecutionContext) -> Any:
        """Load data from source."""
        source = step.config.get("source")
        source_type = step.config.get("source_type", "file")

        if source_type == "file":
            path = Path(step.config.get("path", ""))
            if not Path(step.config.get("path", "")).exists():
                raise FileNotFoundError(f"Source file not found: {path}")
            with open(path, "rb") as f:
                return f.read()
        elif source_type == "url":
            import httpx
            async with httpx.AsyncClient() as client:
                resp = await httpx.AsyncClient().get(step.config["url"])
                resp.raise_for_status()
                return resp.content
        elif source_type == "variable":
            var_name = step.config.get("variable_name")
            return context.variables.get(step.config.get("variable_name"))
        elif source_type == "previous_step":
            dep_id = step.config.get("from_step")
            return context.outputs.get(step.config.get("from_step"))

        return None

    async def _execute_transform(self, step: PipelineStep, context: PipelineExecutionContext) -> Any:
        """Transform data using various operations."""
        operation = step.config.get("operation")
        input_data = self._get_step_input(step, context)

        if operation == "map":
            # Map function over array
            func = step.config.get("function")
            data = input_data if isinstance(input_data, list) else [input_data]
            return [eval(func, {"item": item}) for item in data]

        elif operation == "filter":
            # Filter array
            condition = step.config.get("condition")
            data = input_data if isinstance(input_data, list) else [input_data]
            return [item for item in data if self._eval_condition(condition, item)]

        elif operation == "map":
            # Map with expression
            expr = step.config.get("expression")
            data = input_data if isinstance(input_data, list) else [input_data]
            return [eval(expr, {"item": item, **context.variables}) for item in data]

        elif operation == "reduce":
            # Reduce array
            initial = step.config.get("initial", None)
            func = step.config.get("function")
            data = input_data if isinstance(input_data, list) else [input_data]
            result = initial
            for item in data:
                result = eval(func, {"acc": result, "item": item, **context.variables})
            return result

        elif operation == "rename":
            # Rename keys
            mapping = step.config.get("mapping", {})
            if isinstance(input_data, dict):
                return {mapping.get(k, k): v for k, v in input_data.items()}
            return input_data

        elif operation == "select":
            # Select fields
            fields = step.config.get("fields", [])
            if isinstance(input_data, dict):
                return {k: input_data[k] for k in fields if k in input_data}
            return input_data

        return None

    async def _execute_process(self, step: PipelineStep, context: PipelineExecutionContext) -> Any:
        """Execute media processing step."""
        tool = step.config.get("tool")
        params = step.config.get("params", {})

        # Resolve input references
        input_data = self._get_step_input(step, context)

        if tool == "photo":
            return await self._process_photo(step.config, context)
        elif tool == "video":
            return await self._process_video(step, context)
        elif tool == "audio":
            return await self._process_audio(step, context)
        else:
            # Generic tool execution
            from packages.agent_core import create_agent_core
            # Would integrate with agent core
            return {"status": "processed"}

    async def _execute_save(self, step: PipelineStep, context: PipelineExecutionContext) -> Any:
        """Save output to destination."""
        dest = step.config.get("destination")
        format = step.config.get("format", "json")
        data = self._get_step_input(step, context)

        if dest_type == "file":
            path = Path(step.config["path"])
            path.parent.mkdir(parents=True, exist_ok=True)
            if isinstance(data, (dict, list)):
                import json
                Path(step.config["path"]).write_text(json.dumps(data, indent=2))
            elif isinstance(data, bytes):
                Path(step.config["path"]).write_bytes(data)
            else:
                Path(step.config["path"]).write_text(str(data))
            return {"saved": True, "path": str(path)}

        elif dest_type == "variable":
            var_name = step.config.get("variable_name")
            context.variables[var_name] = data
            return {"saved": True, "variable": var_name}

        return {"saved": True}

    async def _execute_condition(self, step: PipelineStep, context: PipelineExecutionContext) -> Any:
        """Evaluate condition and determine next step."""
        condition = step.config.get("condition")
        if not condition:
            return True

        # Evaluate condition
        result = eval(step.condition, {"__builtins__": {}}, {
            **context.variables,
            **context.outputs,
        })

        return result

    async def _execute_branch(self, step: PipelineStep, context: PipelineExecutionContext) -> Any:
        """Branch execution based on condition."""
        condition = step.config.get("condition")
        true_step = step.config.get("true_step")
        false_step = step.config.get("false_step")

        result = await self._execute_condition(step, context)

        if result:
            return {"next_step": true_step}
        else:
            return {"next_step": false_step}

    async def _execute_merge(self, step: PipelineStep, context: PipelineExecutionContext) -> Any:
        """Merge multiple inputs."""
        merge_type = step.config.get("merge_type", "merge")
        inputs = step.config.get("inputs", [])

        merged = {}
        for input_key in inputs:
            if input_key in context.outputs:
                if merge_type == "merge":
                    merged.update(context.outputs[input_key])
                elif merge_type == "concat":
                    if isinstance(context.outputs[input_key], list):
                        merged.extend(context.outputs[input_key])
                    else:
                        merged.append(context.outputs[input_key])

        return merged

    async def _execute_parallel(self, step: PipelineStep, context: PipelineExecutionContext) -> Any:
        """Execute multiple sub-steps in parallel."""
        parallel_steps = step.config.get("steps", [])
        tasks = []

        for sub_step in parallel_steps:
            task = asyncio.create_task(self._execute_step(sub_step, context))
            tasks.append(task)

        results = await asyncio.gather(*tasks, return_exceptions=True)

        results_dict = {}
        for i, result in enumerate(results):
            if isinstance(result, Exception):
                logger.error(f"Parallel step {i} failed: {result}")
            else:
                results_dict[f"step_{i}"] = result

        return results_dict


def create_media_pipeline(
    photo_editor=None,
    video_editor=None,
    audio_processor=None,
    config: Optional[Dict] = None,
) -> MediaPipeline:
    """Factory function to create media pipeline."""
    return MediaPipeline(
        photo_editor=photo_editor,
        video_editor=video_editor,
        audio_processor=audio_processor,
        config=config,
    )


# Built-in Pipeline Templates
def create_video_processing_pipeline(
    input_path: str,
    output_path: str,
    operations: List[Dict],
) -> PipelineDefinition:
    """Create a video processing pipeline."""
    steps = []

    # Load video
    steps.append(PipelineStep(
        id="load_video",
        type=PipelineStepType.LOAD,
        name="Load Video",
        config={"source": "file", "path": input_path},
    ))

    # Add operations
    for i, op in enumerate(operations):
        steps.append(PipelineStep(
            id=f"op_{i}",
            type=PipelineStepType.PROCESS,
            name=f"Operation {i}",
            config={"tool": "video", "params": op},
            depends_on=["load_video"] if i == 0 else [f"op_{i-1}"],
        ))

    # Save output
    steps.append(PipelineStep(
        id="save_output",
        type=PipelineStepType.SAVE,
        name="Save Output",
        config={"destination": "file", "path": output_path, "format": "mp4"},
        depends_on=[f"op_{len(operations)-1}"] if operations else ["load_video"],
    ))

    return PipelineDefinition(
        id=f"video_pipeline_{hashlib.md5(input_path.encode()).hexdigest()[:8]}",
        name=f"Video Processing: {Path(input_path).name}",
        steps=steps,
    )


def create_photo_batch_pipeline(
    input_dir: str,
    output_dir: str,
    operations: List[Dict],
) -> PipelineDefinition:
    """Create a batch photo processing pipeline."""
    steps = []

    # Load all images
    steps.append(PipelineStep(
        id="load_images",
        type=PipelineStepType.LOAD,
        name="Load Images",
        config={"source": "directory", "path": input_dir, "pattern": "*.jpg,*.png,*.jpeg"},
    ))

    # Process each image
    for i, op in enumerate(operations):
        steps.append(PipelineStep(
            id=f"process_{i}",
            type=PipelineStepType.PROCESS,
            name=f"Process {i}",
            config={"tool": "photo", "params": op},
            depends_on=["load_images"],
        ))

    # Save outputs
    steps.append(PipelineStep(
        id="save_outputs",
        type=PipelineStepType.SAVE,
        name="Save Outputs",
        config={"destination": "directory", "path": output_dir},
        depends_on=[f"process_{i}" for i in range(len(operations))],
    ))

    return PipelineDefinition(
        id=f"batch_photo_{hashlib.md5(input_dir.encode()).hexdigest()[:8]}",
        name=f"Batch Photo Processing: {Path(input_dir).name}",
        steps=steps,
    )