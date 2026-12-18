"""Cron expression parser and scheduler utilities."""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import List, Optional, Set, Iterator
from croniter import croniter


@dataclass
class CronField:
    """Represents a single cron field."""
    name: str
    min_val: int
    max_val: int
    values: Set[int]
    step: int = 1


class CronParser:
    """Parse and validate cron expressions."""

    # Standard cron field definitions
    FIELDS = [
        CronField("minute", 0, 59, set()),
        CronField("hour", 0, 23, set()),
        CronField("day_of_month", 1, 31, set()),
        CronField("month", 1, 12, set()),
        CronField("day_of_week", 0, 7, set()),  # 0 and 7 both = Sunday
    ]

    # Month and day names
    MONTH_NAMES = {
        "jan": 1, "feb": 2, "mar": 3, "apr": 4, "may": 5, "jun": 6,
        "jul": 7, "aug": 8, "sep": 9, "oct": 10, "nov": 11, "dec": 12,
    }

    DAY_NAMES = {
        "sun": 0, "mon": 1, "tue": 2, "wed": 3, "thu": 3, "fri": 5, "sat": 6,
        "sun": 7,  # Both 0 and 7 = Sunday
    }

    def __init__(self, expression: str):
        self.expression = expression.strip()
        self.fields: List[CronField] = []
        self._parse()

    def _parse(self):
        """Parse cron expression into fields."""
        parts = self.expression.split()
        if len(parts) != 5:
            raise ValueError(f"Cron expression must have 5 fields, got {len(parts)}: {self.expression}")

        for i, (part, field_def) in enumerate(zip(parts, self.FIELDS)):
            field = CronField(
                name=field_def.name,
                min_val=field_def.min_val,
                max_val=field_def.max_val,
                values=set(),
            )
            self._parse_field(part, field, i)
            self.fields.append(field)

    def _parse_field(self, part: str, field: CronField, field_index: int):
        """Parse a single cron field."""
        # Handle names for month and day of week
        if field_index == 3:  # month
            part = self._replace_names(part, self.MONTH_NAMES)
        elif field_index == 4:  # day of week
            part = self._replace_names(part, self.DAY_NAMES)

        # Split by comma for multiple values
        for segment in part.split(','):
            self._parse_segment(segment, field)

    def _replace_names(self, part: str, names: dict) -> str:
        """Replace name aliases with numbers."""
        for name, value in names.items():
            part = re.sub(rf'\b{name}\b', str(value), part, flags=re.IGNORECASE)
        return part

    def _parse_segment(self, segment: str, field: CronField):
        """Parse a single segment (e.g., '1-5', '*/2', '3')."""
        # Handle step
        if '/' in segment:
            range_part, step_str = segment.split('/', 1)
            step = int(step_str)
        else:
            range_part = segment
            step = 1

        # Handle range
        if '-' in range_part:
            start_str, end_str = range_part.split('-', 1)
            start = self._parse_value(start_str, field)
            end = self._parse_value(end_str, field)

            if start > end:
                raise ValueError(f"Invalid range {start}-{end} in field {field.name}")

            for val in range(start, end + 1, step):
                if field.min_val <= val <= field.max_val:
                    field.values.add(val)
        else:
            # Single value
            val = self._parse_value(range_part, field)
            if field.min_val <= val <= field.max_val:
                field.values.add(val)

    def _parse_value(self, value: str, field: CronField) -> int:
        """Parse a single value."""
        try:
            val = int(value)
        except ValueError:
            raise ValueError(f"Invalid value '{value}' in field {field.name}")

        if not (field.min_val <= val <= field.max_val):
            raise ValueError(f"Value {val} out of range [{field.min_val}-{field.max_val}] for field {field.name}")

        return val

    def validate(self) -> List[str]:
        """Validate the cron expression and return any warnings."""
        warnings = []

        for field in self.fields:
            if not field.values:
                warnings.append(f"Field {field.name} has no valid values")

        return warnings

    def matches(self, dt: datetime) -> bool:
        """Check if a datetime matches this cron expression."""
        return (
            dt.minute in self.fields[0].values and
            dt.hour in self.fields[1].values and
            dt.day in self.fields[2].values and
            dt.month in self.fields[3].values and
            (dt.weekday() + 1) % 7 in self.fields[4].values  # Convert to 0-7 (Sun=7)
        )

    def next_run(self, after: Optional[datetime] = None) -> Optional[datetime]:
        """Get next matching datetime after the given time."""
        try:
            base = after or datetime.now()
            cron = croniter(self.expression, base)
            return cron.get_next(datetime)
        except Exception:
            return None

    def previous_run(self, before: Optional[datetime] = None) -> Optional[datetime]:
        """Get previous matching datetime before the given time."""
        try:
            base = before or datetime.now()
            cron = croniter(self.expression, base)
            return cron.get_prev(datetime)
        except Exception:
            return None

    def get_next_n(self, n: int, after: Optional[datetime] = None) -> List[datetime]:
        """Get next n matching datetimes."""
        results = []
        current = after or datetime.now()

        for _ in range(n):
            next_run = self.next_run(current)
            if next_run:
                results.append(next_run)
                current = next_run
            else:
                break

        return results

    def __str__(self) -> str:
        return self.expression

    def __repr__(self) -> str:
        return f"CronParser('{self.expression}')"


# Convenience functions
def parse_cron(expression: str) -> CronParser:
    """Parse a cron expression."""
    return CronParser(expression)


def next_cron_run(expression: str, after: Optional[datetime] = None) -> Optional[datetime]:
    """Get next run time for a cron expression."""
    parser = CronParser(expression)
    return parser.next_run(after)


def cron_matches(expression: str, dt: datetime) -> bool:
    """Check if a datetime matches a cron expression."""
    parser = CronParser(expression)
    return parser.matches(dt)


# Common cron expressions
COMMON_CRONS = {
    "every_minute": "* * * * *",
    "every_5_minutes": "*/5 * * * *",
    "every_15_minutes": "*/15 * * * *",
    "every_30_minutes": "*/30 * * * *",
    "hourly": "0 * * * *",
    "every_2_hours": "0 */2 * * *",
    "every_6_hours": "0 */6 * * *",
    "daily_midnight": "0 0 * * *",
    "daily_noon": "0 12 * * *",
    "daily_6am": "0 6 * * *",
    "daily_9am": "0 9 * * *",
    "weekly_monday": "0 0 * * 1",
    "weekly_friday": "0 0 * * 5",
    "monthly_first": "0 0 1 * *",
    "monthly_last": "0 0 L * *",  # Requires special handling
    "yearly": "0 0 1 1 *",
}