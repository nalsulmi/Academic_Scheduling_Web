"""
scheduler.py — wraps GA_runner.py and pso_algorithm.py for the web API.

Place this file at:  app/services/scheduler.py
Place GA_runner.py and schedule_maker.py at the project root
(same level as university.xml).
"""

import os
import sys
import time
import random
from typing import List
from sqlalchemy.orm import Session

from app.schemas import ScheduleResult, ScheduleSlot

# ── Add project root to path so we can import GA_runner ──────────────────────
_PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
if _PROJECT_ROOT not in sys.path:
    sys.path.insert(0, _PROJECT_ROOT)

import schedule_maker
import GA_runner as ga_module
from GA_runner import ImamuData, _run_ga, OBJECTIVE_UNIVERSITY, OBJECTIVE_INSTRUCTOR, OBJECTIVE_STUDENT


# ── Constants ─────────────────────────────────────────────────────────────────
XML_FILE = os.path.join(_PROJECT_ROOT, "university.xml")

OBJ_META = {
    OBJECTIVE_UNIVERSITY: {
        "label": "University-Optimized",
        "description": "Best overall schedule — minimises all hard and soft conflicts",
    },
    OBJECTIVE_INSTRUCTOR: {
        "label": "Instructor-Optimized",
        "description": "Compact teaching days, minimal gaps, balanced workloads",
    },
    OBJECTIVE_STUDENT: {
        "label": "Student-Optimized",
        "description": "Consecutive lectures, fewer study days, no late slots",
    },
}

# Cache the ImamuData so we don't reload XML on every request
_data_cache = None


def _get_data(max_sections: int = 60) -> ImamuData:
    global _data_cache
    if _data_cache is None:
        _data_cache = ImamuData(XML_FILE, max_sections=max_sections)
        schedule_maker.data = _data_cache
    return _data_cache


def _slots_to_api(schedule_obj) -> List[ScheduleSlot]:
    """Convert a GA Schedule object to a list of ScheduleSlot for the API."""
    slots = []
    for cls in schedule_obj._classes:
        sec  = cls.get_section()
        course = sec.get_course()
        slots.append(ScheduleSlot(
            course_code    = course.get_id(),
            course_name    = course.get_name(),
            section_id     = sec.get_id(),
            department     = sec.get_dept_name(),
            instructor_name= cls.get_instructor().get_name(),
            room           = cls.get_room().get_number(),
            day            = cls.get_day().get_day(),
            time           = cls.get_meetingTime().get_time(),
            credits        = course.get_credits(),
            level          = course.get_level(),
            gender         = sec.get_gender(),
        ))
    return slots


def run_schedule_generation(
    db: Session,
    selected_course_ids: List[int],
    algorithm: str = "GA",
    objective: str = "student",
    preferred_gender: str = "Male",
    max_sections: int = 60,
    pop_size: int = 50,
    mutation_rate: float = 0.15,
    top_n: int = 3,
) -> List[ScheduleResult]:

    data = _get_data(max_sections)
    schedule_maker.data = data
    schedule_maker.POPULATION_SIZE         = pop_size
    schedule_maker.MUTATION_RATE           = mutation_rate
    schedule_maker.NUMB_OF_ELITE_SCHEDULES = max(3, pop_size // 33)

    # تحديد الـ objectives
    if objective == "all":
        objectives = [OBJECTIVE_UNIVERSITY, OBJECTIVE_INSTRUCTOR, OBJECTIVE_STUDENT]
    else:
        obj_map = {
            "university": OBJECTIVE_UNIVERSITY,
            "instructor": OBJECTIVE_INSTRUCTOR,
            "student":    OBJECTIVE_STUDENT,
        }
        objectives = [obj_map.get(objective, OBJECTIVE_STUDENT)]

    results: List[ScheduleResult] = []
    rank = 1

    for obj in objectives:
        meta = OBJ_META[obj]

        if algorithm.upper() == "PSO":
            import pso_runner as pso_module
            pso_module.schedule_maker.data = data
            pso_module.schedule_maker.PRAYER_SLOTS  = schedule_maker.PRAYER_SLOTS
            pso_module.schedule_maker.MALE_ROOMS    = schedule_maker.MALE_ROOMS
            pso_module.schedule_maker.FEMALE_ROOMS  = schedule_maker.FEMALE_ROOMS
            pso_module.schedule_maker.SLOT_ORDER    = schedule_maker.SLOT_ORDER
            pso_module.schedule_maker.CONSECUTIVE_PAIRS = schedule_maker.CONSECUTIVE_PAIRS
            pso_module.CURRENT_OBJECTIVE = obj
            schedules = pso_module._run_pso(
                label=meta["label"],
                objective=obj,
                data=data,
                swarm_size=pop_size,
                mutation_rate=mutation_rate,
                top_n=top_n,
            )
        else:
            ga_module.CURRENT_OBJECTIVE = obj
            schedules = _run_ga(
                label=meta["label"],
                objective=obj,
                data=data,
                pop_size=pop_size,
                mutation_rate=mutation_rate,
                top_n=top_n,
            )

        for sched in schedules:
            results.append(ScheduleResult(
                rank        = rank,
                label       = meta["label"],
                description = meta["description"],
                fitness     = round(sched.get_fitness(), 4),
                conflicts   = round(sched.get_numbOfConflicts(), 2),
                objective   = obj,
                slots       = _slots_to_api(sched),
            ))
            rank += 1

    results.sort(key=lambda r: r.fitness, reverse=True)
    for i, r in enumerate(results, 1):
        r.rank = i

    return results[:top_n]


def _slots_from_dict(schedule_data: list) -> List[ScheduleSlot]:
    """Convert PSO raw dict output to ScheduleSlot list."""
    slots = []
    for item in schedule_data:
        slots.append(ScheduleSlot(
            course_code     = item.get("course_code", ""),
            course_name     = item.get("course_name", ""),
            section_id      = item.get("section_id", ""),
            department      = item.get("department", ""),
            instructor_name = item.get("professor_name", item.get("instructor_name", "")),
            room            = item.get("room_id", ""),
            day             = item.get("day", ""),
            time            = item.get("start", item.get("time", "")),
            credits         = item.get("credits", 3),
            level           = item.get("level", 1),
            gender          = item.get("gender", "Male"),
        ))
    return slots
