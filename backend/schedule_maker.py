import prettytable
import random as rnd

# ============================================================
# GA Parameters
# ============================================================
POPULATION_SIZE = 50
CROSSOVER_RATE = 0.8
NUMB_OF_ELITE_SCHEDULES   = 2
TOURNAMENT_SELECTION_SIZE = 8
MUTATION_RATE = 0.15

# ============================================================
# Constraint Weights
# ============================================================
HARD_WEIGHT = 1.0
SOFT_WEIGHT = 0.1

# ============================================================
# IMAMU Constants (populated from GA_runner.py)
# ============================================================
MALE_ROOMS        = []
FEMALE_ROOMS      = []
SLOT_ORDER        = {}   # e.g. {"08:25-09:15": 0, ...}
PRAYER_SLOTS      = set()
CONSECUTIVE_PAIRS = []   # [(slot_i, slot_i+1), ...] valid consecutive pairs


# ============================================================
# Day
# ============================================================
class Day:
    def __init__(self, day):
        self._day = day
    def get_day(self): return self._day


# ============================================================
# Course — static course data
# ============================================================
class Course:
    def __init__(self, course_id, name, level, is_lab=False,
                 dept_name="", credits=3, prerequisites=None):
        self._id            = course_id
        self._name          = name
        self._level         = level
        self._is_lab        = is_lab
        self._dept_name     = dept_name
        self._credits       = credits
        self._prerequisites = prerequisites or []

    def get_id(self):            return self._id
    def get_name(self):          return self._name
    def get_level(self):         return self._level
    def get_is_lab(self):        return self._is_lab
    def get_dept_name(self):     return self._dept_name
    def get_credits(self):       return self._credits
    def get_prerequisites(self): return self._prerequisites
    def __str__(self):           return f"{self._id} - {self._name}"


# ============================================================
# Section — core scheduling unit
# ============================================================
class Section:
    def __init__(self, section_id, course, gender, enrolled, capacity,
                 eligible_instructors):
        self._id                   = section_id
        self._course               = course
        self._gender               = gender
        self._enrolled             = enrolled
        self._capacity             = capacity
        self._eligible_instructors = eligible_instructors

    def get_id(self):                   return self._id
    def get_course(self):               return self._course
    def get_gender(self):               return self._gender
    def get_enrolled(self):             return self._enrolled
    def get_capacity(self):             return self._capacity
    def get_eligible_instructors(self): return self._eligible_instructors
    def get_level(self):                return self._course.get_level()
    def get_is_lab(self):               return self._course.get_is_lab()
    def get_dept_name(self):            return self._course.get_dept_name()
    def get_credits(self):              return self._course.get_credits()
    def __str__(self):
        return f"{self._id} | {self._course.get_name()} | {self._gender} | enrolled={self._enrolled}"


# ============================================================
# Instructor
# ============================================================
class Instructor:
    def __init__(self, inst_id, name):
        self._id         = inst_id
        self._name       = name
        self._gender     = 'Male'
        self._department = ''
        self._max_load   = 5
        self._min_load   = 0
        self._min_hours  = 12   # minimum required teaching hours
        self._max_hours  = 18   # maximum allowed teaching hours

    def get_id(self):       return self._id
    def get_name(self):     return self._name
    def get_max_load(self): return self._max_load
    def get_min_load(self): return self._min_load
    def __str__(self):      return self._name


# ============================================================
# Room
# ============================================================
class Room:
    def __init__(self, number, seating_capacity, gender=''):
        self._number           = number
        self._seating_capacity = seating_capacity
        self._gender           = gender

    def get_number(self):          return self._number
    def get_seatingCapacity(self): return self._seating_capacity
    def get_gender(self):          return self._gender


# ============================================================
# MeetingTime
# ============================================================
class MeetingTime:
    def __init__(self, time):
        self._time = time
    def get_time(self): return self._time


# ============================================================
# ClassSlot — a single time slot (50 minutes)
# ============================================================
class ClassSlot:
    def __init__(self, slot_id, dept, section):
        self._id          = slot_id
        self._dept        = dept
        self._section     = section
        self._instructor  = None
        self._meetingTime = None
        self._day         = None
        self._room        = None

    def get_id(self):          return self._id
    def get_dept(self):        return self._dept
    def get_section(self):     return self._section
    def get_course(self):      return self._section
    def get_instructor(self):  return self._instructor
    def get_meetingTime(self): return self._meetingTime
    def get_room(self):        return self._room
    def get_day(self):         return self._day

    def set_instructor(self, i):   self._instructor  = i
    def set_meetingTime(self, mt): self._meetingTime = mt
    def set_day(self, d):          self._day         = d
    def set_room(self, r):         self._room        = r

    def __str__(self):
        return (f"{self._dept.get_name()},"
                f"{self._section.get_id()},"
                f"{self._room.get_number() if self._room else 'None'},"
                f"{self._instructor.get_id() if self._instructor else 'None'},"
                f"{self._meetingTime.get_time() if self._meetingTime else 'None'},"
                f"{self._day.get_day() if self._day else 'None'}")

Class = ClassSlot


# ============================================================
# SectionGroup — the GA genetic unit (one gene = one section assignment)
# credits=2 → two separate slots on two different days
# credits=3 → two consecutive slots (day 1) + one slot (day 2)
# ============================================================
class SectionGroup:
    """
    Represents one complete section with all its weekly slots.
    credits=2 → 2 slots on the same day back-to-back
    credits=3 → 2 consecutive slots (day1) + 1 slot (day2)
    The GA treats each SectionGroup as a single genetic unit.
    """
    def __init__(self, group_id, dept, section):
        self._id      = group_id
        self._dept    = dept
        self._section = section
        self._slots   = []   # list of ClassSlot objects

    def get_id(self):      return self._id
    def get_dept(self):    return self._dept
    def get_section(self): return self._section
    def get_slots(self):   return self._slots

    def add_slot(self, slot):
        self._slots.append(slot)

    def __str__(self):
        return f"Group({self._section.get_id()}) slots={len(self._slots)}"


# ============================================================
# Data
# ============================================================
class Data:
    def __init__(self):
        self._rooms        = []
        self._meetingTimes = []
        self._instructors  = []
        self._days         = []
        self._courses      = []
        self._sections     = []
        self._depts        = []

    def get_rooms(self):           return self._rooms
    def get_instructors(self):     return self._instructors
    def get_courses(self):         return self._courses
    def get_sections(self):        return self._sections
    def get_depts(self):           return self._depts
    def get_meetingTimes(self):    return self._meetingTimes
    def get_days(self):            return self._days
    def get_numberOfClasses(self): return len(self._sections)
    def get_male_rooms(self):      return [r for r in self._rooms if r.get_gender() == 'Male']
    def get_female_rooms(self):    return [r for r in self._rooms if r.get_gender() == 'Female']

# ============================================================
# Department
# ============================================================
class Department:
    def __init__(self, name, sections):
        self._name     = name
        self._sections = sections

    def get_name(self):     return self._name
    def get_sections(self): return self._sections
    def get_courses(self):  return self._sections

# ============================================================
# Schedule
# ============================================================
class Schedule:
    def __init__(self):
        self._data             = data
        self._groups           = []   # list of SectionGroup objects
        self._numbOfConflicts  = 0
        self._fitness          = -1
        self._isFitnessChanged = True
        self._slot_counter     = 0

    @property
    def _classes(self):
        """Backward compatibility — returns all slots"""
        return [slot for g in self._groups for slot in g.get_slots()]

    def get_classes(self):
        self._isFitnessChanged = True
        return self._classes

    def get_groups(self):
        self._isFitnessChanged = True
        return self._groups

    def get_numbOfConflicts(self): return self._numbOfConflicts

    def get_fitness(self):
        if self._isFitnessChanged:
            self._fitness          = self.calculate_fitness()
            self._isFitnessChanged = False
        return self._fitness

    # --- NEW PSO HELPER METHODS ---
    def flag_state_changed(self):
        """Forces the schedule to recalculate fitness on the next check. Required for PSO."""
        self._isFitnessChanged = True

    def extract_group_state(self):
        """Extracts the state of the schedule at the SectionGroup level for PSO."""
        state = []
        for group in self._groups:
            group_state = []
            for slot in group.get_slots():
                group_state.append({
                    'room': slot.get_room(),
                    'instructor': slot.get_instructor(),
                    'time': slot.get_meetingTime(),
                    'day': slot.get_day()
                })
            state.append(group_state)
        return state

    def apply_group_state(self, state):
        """Applies a previously extracted group state back to the schedule."""
        for g_idx, group in enumerate(self._groups):
            for s_idx, slot in enumerate(group.get_slots()):
                slot.set_room(state[g_idx][s_idx]['room'])
                slot.set_instructor(state[g_idx][s_idx]['instructor'])
                slot.set_meetingTime(state[g_idx][s_idx]['time'])
                slot.set_day(state[g_idx][s_idx]['day'])
        self.flag_state_changed()
    # ------------------------------

    def _pick_consecutive_pair(self, allowed_times):
        """Selects a random valid consecutive slot pair"""
        valid_pairs = [(a, b) for (a, b) in CONSECUTIVE_PAIRS
                       if a in {t.get_time() for t in allowed_times}
                       and b in {t.get_time() for t in allowed_times}]
        if not valid_pairs:
            # fallback: two random consecutive pairs
            t1 = allowed_times[rnd.randrange(len(allowed_times))]
            t2 = allowed_times[rnd.randrange(len(allowed_times))]
            return t1, t2
        pair = valid_pairs[rnd.randrange(len(valid_pairs))]
        time_map = {t.get_time(): t for t in allowed_times}
        return time_map[pair[0]], time_map[pair[1]]

    def _make_group(self, dept, section, instructor, room, day):
        """Builds a SectionGroup based on course credits"""
        credits       = section.get_credits()
        allowed_times = [t for t in data.get_meetingTimes()
                         if t.get_time() not in PRAYER_SLOTS]
        group = SectionGroup(self._slot_counter, dept, section)
        self._slot_counter += 1

        if credits == 2:
            # two separate days × one slot each
            day1 = data.get_days()[rnd.randrange(len(data.get_days()))]
            day2 = day1
            while day2 == day1:
                day2 = data.get_days()[rnd.randrange(len(data.get_days()))]
            t1   = allowed_times[rnd.randrange(len(allowed_times))]
            t2   = allowed_times[rnd.randrange(len(allowed_times))]
            for d, t in [(day1, t1), (day2, t2)]:
                slot = ClassSlot(self._slot_counter, dept, section)
                self._slot_counter += 1
                slot.set_instructor(instructor)
                slot.set_room(room)
                slot.set_day(d)
                slot.set_meetingTime(t)
                group.add_slot(slot)

        elif credits == 3:
            # day1: two consecutive slots + day2: one slot
            day1   = data.get_days()[rnd.randrange(len(data.get_days()))]
            day2   = data.get_days()[rnd.randrange(len(data.get_days()))]
            t_a, t_b = self._pick_consecutive_pair(allowed_times)
            t_c      = allowed_times[rnd.randrange(len(allowed_times))]
            for d, t in [(day1, t_a), (day1, t_b), (day2, t_c)]:
                slot = ClassSlot(self._slot_counter, dept, section)
                self._slot_counter += 1
                slot.set_instructor(instructor)
                slot.set_room(room)
                slot.set_day(d)
                slot.set_meetingTime(t)
                group.add_slot(slot)

        elif credits == 4:
            # day1: two consecutive slots + day2: two consecutive slots
            day1     = data.get_days()[rnd.randrange(len(data.get_days()))]
            day2     = data.get_days()[rnd.randrange(len(data.get_days()))]
            t_a, t_b = self._pick_consecutive_pair(allowed_times)
            t_c, t_d = self._pick_consecutive_pair(allowed_times)
            for d, t in [(day1, t_a), (day1, t_b), (day2, t_c), (day2, t_d)]:
                slot = ClassSlot(self._slot_counter, dept, section)
                self._slot_counter += 1
                slot.set_instructor(instructor)
                slot.set_room(room)
                slot.set_day(d)
                slot.set_meetingTime(t)
                group.add_slot(slot)

        return group

    def initialize(self):
        male_rooms   = data.get_male_rooms()
        female_rooms = data.get_female_rooms()
        allowed_times = [t for t in data.get_meetingTimes()
                         if t.get_time() not in PRAYER_SLOTS]

        for dept in data.get_depts():
            for section in dept.get_sections():
                gender_rooms = (male_rooms if section.get_gender() == 'Male'
                                else female_rooms)
                if not gender_rooms:
                    gender_rooms = data.get_rooms()

                room       = gender_rooms[rnd.randrange(len(gender_rooms))]
                instructors = section.get_eligible_instructors()
                instructor  = instructors[rnd.randrange(len(instructors))]
                day         = data.get_days()[rnd.randrange(len(data.get_days()))]

                group = self._make_group(dept, section, instructor, room, day)
                self._groups.append(group)
        return self

    def calculate_fitness(self):
        """
        HARD (1.0):
          HC1  Instructor double-booking
          HC2  Room double-booking
          HC3  Student group conflict
          HC4  Room capacity < enrolled
          HC5  Prayer time
          HC6  Gender separation
          HC7  Prerequisites conflict
          HC8  Instructor min load

        SOFT (0.1):
          SC1  Instructor preference (avoid last slot)
          SC2  Minimize gaps
          SC3  Workload balance
          SC4  Consecutive sections for same course
        """
        self._numbOfConflicts = 0.0
        classes = self._classes

        instructor_workload = {}
        for cls in classes:
            iid = cls.get_instructor().get_id()
            instructor_workload[iid] = instructor_workload.get(iid, 0) + 1

        course_schedule_map = {}
        for cls in classes:
            cid = cls.get_section().get_course().get_id()
            key = (cls.get_day().get_day(), cls.get_meetingTime().get_time())
            course_schedule_map.setdefault(cid, []).append(key)

        last_slot_idx = max(SLOT_ORDER.values()) if SLOT_ORDER else 99

        for i in range(len(classes)):
            ci    = classes[i]
            sec_i = ci.get_section()

            # HC4
            if ci.get_room().get_seatingCapacity() < sec_i.get_enrolled():
                self._numbOfConflicts += HARD_WEIGHT

            # HC5
            if ci.get_meetingTime().get_time() in PRAYER_SLOTS:
                self._numbOfConflicts += HARD_WEIGHT

            # HC6
            room_num = ci.get_room().get_number()
            if sec_i.get_gender() == 'Female' and room_num in MALE_ROOMS:
                self._numbOfConflicts += HARD_WEIGHT
            if sec_i.get_gender() == 'Male' and room_num in FEMALE_ROOMS:
                self._numbOfConflicts += HARD_WEIGHT

            # HC7: Prerequisites
            prereqs = sec_i.get_course().get_prerequisites()
            if prereqs:
                my_key = (ci.get_day().get_day(), ci.get_meetingTime().get_time())
                for prereq_id in prereqs:
                    if prereq_id in course_schedule_map:
                        if my_key in course_schedule_map[prereq_id]:
                            self._numbOfConflicts += HARD_WEIGHT

            # SC1: Avoid last time slot of the day
            if SLOT_ORDER.get(ci.get_meetingTime().get_time(), 0) == last_slot_idx:
                self._numbOfConflicts += SOFT_WEIGHT

            for j in range(i + 1, len(classes)):
                cj    = classes[j]
                sec_j = cj.get_section()

                same_slot = (ci.get_meetingTime() == cj.get_meetingTime() and
                             ci.get_day()         == cj.get_day())

                if same_slot:
                    # HC1
                    if ci.get_instructor() == cj.get_instructor():
                        self._numbOfConflicts += HARD_WEIGHT
                    # HC2
                    if ci.get_room() == cj.get_room():
                        self._numbOfConflicts += HARD_WEIGHT
                    # HC3
                    same_level  = sec_i.get_level()  == sec_j.get_level()
                    same_gender = sec_i.get_gender() == sec_j.get_gender()
                    same_course = sec_i.get_course().get_id() == sec_j.get_course().get_id()
                    both_labs   = sec_i.get_is_lab() and sec_j.get_is_lab()
                    if same_level and same_gender and not same_course and not both_labs:
                        self._numbOfConflicts += HARD_WEIGHT

                # SC2: Minimize gaps
                if (ci.get_day() == cj.get_day() and
                        ci.get_instructor() == cj.get_instructor()):
                    si = SLOT_ORDER.get(ci.get_meetingTime().get_time(), -1)
                    sj = SLOT_ORDER.get(cj.get_meetingTime().get_time(), -1)
                    if si != -1 and sj != -1 and abs(si - sj) > 1:
                        self._numbOfConflicts += SOFT_WEIGHT

        # HC8: Instructor min load
        for inst in data.get_instructors():
            load = instructor_workload.get(inst.get_id(), 0)
            if load < inst.get_min_load():
                self._numbOfConflicts += HARD_WEIGHT

        # SC3: Workload balance
        if len(instructor_workload) > 1:
            avg = sum(instructor_workload.values()) / len(instructor_workload)
            for load in instructor_workload.values():
                if load > avg * 2:
                    self._numbOfConflicts += SOFT_WEIGHT

        # SC4: Sections of same course should be scheduled consecutively
        # Gather slots per course and check if they are consecutive
        course_slots = {}
        for cls in classes:
            cid = cls.get_section().get_course().get_id()
            day = cls.get_day().get_day()
            idx = SLOT_ORDER.get(cls.get_meetingTime().get_time(), -1)
            course_slots.setdefault(cid, []).append((day, idx))

        for cid, day_slots in course_slots.items():
            # Sort by day and slot index
            by_day = {}
            for (day, idx) in day_slots:
                by_day.setdefault(day, []).append(idx)
            for day, idxs in by_day.items():
                idxs.sort()
                # If sections are on the same day, prefer them to be back-to-back
                for k in range(len(idxs) - 1):
                    gap = idxs[k+1] - idxs[k]
                    if gap > 1:
                        self._numbOfConflicts += SOFT_WEIGHT * gap

        return 1.0 / (1.0 + self._numbOfConflicts)

    def __str__(self):
        return ", ".join([str(g) for g in self._groups])


# ============================================================
# Population
# ============================================================
class Population:
    def __init__(self, size):
        self._size      = size
        self._schedules = []
        for _ in range(size):
            self._schedules.append(Schedule().initialize())

    def get_schedules(self): return self._schedules


# ============================================================
# GeneticAlgorithm — treats SectionGroups as genetic units
# ============================================================
class GeneticAlgorithm:
    def evolve(self, population):
        return self._mutate_population(self._crossover_population(population))

    def _crossover_population(self, pop):
        crossover_pop = Population(0)
        for i in range(NUMB_OF_ELITE_SCHEDULES):
            crossover_pop.get_schedules().append(pop.get_schedules()[i])
        while len(crossover_pop.get_schedules()) < POPULATION_SIZE:
            s1 = self._select_tournament(pop).get_schedules()[0]
            s2 = self._select_tournament(pop).get_schedules()[0]
            crossover_pop.get_schedules().append(self._crossover(s1, s2))
        return crossover_pop

    def _mutate_population(self, population):
        for i in range(NUMB_OF_ELITE_SCHEDULES, POPULATION_SIZE):
            self._mutate(population.get_schedules()[i])
        return population

    def _crossover(self, s1, s2):
        """Uniform crossover at SectionGroup level with crossover rate = 0.8"""
        child = Schedule().initialize()
        for i in range(len(child._groups)):
            if i < len(s1._groups) and i < len(s2._groups):
                if rnd.random() < CROSSOVER_RATE:
                    child._groups[i] = s1._groups[i]
                else:
                    child._groups[i] = s2._groups[i]
                    
        return child

    def _mutate(self, schedule):
        """Mutation at SectionGroup level — fully reassign the selected group"""
        random_schedule = Schedule().initialize()
        for i in range(len(schedule._groups)):
            if MUTATION_RATE > rnd.random() and i < len(random_schedule._groups):
                schedule._groups[i] = random_schedule._groups[i]
        return schedule

    def _select_tournament(self, pop):
        tournament = Population(0)
        for _ in range(TOURNAMENT_SELECTION_SIZE):
            tournament.get_schedules().append(
                pop.get_schedules()[rnd.randrange(0, POPULATION_SIZE)])
        tournament.get_schedules().sort(key=lambda x: x.get_fitness(), reverse=True)
        return tournament


# ============================================================
# DisplayMgr
# ============================================================
class DisplayMgr:
    _HEADERS = [
        'Section ID', 'Course', 'Dept', 'Level', 'Gender',
        'Enrolled', 'Credits', 'Is Lab',
        'Room (Capacity)', 'Instructor', 'Time', 'Day'
    ]

    def _build_row(self, cls):
        sec = cls.get_section()
        return [
            sec.get_id(),
            sec.get_course().get_name(),
            sec.get_dept_name(),
            f"Level {sec.get_level()}",
            sec.get_gender(),
            sec.get_enrolled(),
            sec.get_credits(),
            sec.get_is_lab(),
            f"{cls.get_room().get_number()} ({cls.get_room().get_seatingCapacity()})",
            f"{cls.get_instructor().get_name()} ({cls.get_instructor().get_id()})",
            cls.get_meetingTime().get_time(),
            cls.get_day().get_day()
        ]

    def print_schedule_as_table(self, schedule):
        table = prettytable.PrettyTable(self._HEADERS)
        for cls in schedule.get_classes():
            table.add_row(self._build_row(cls))
        print(table)

    def print_groups_as_table(self, schedule):
        """Print schedule grouped by SectionGroup"""
        headers = ['Section ID', 'Course', 'Credits', 'Gender',
                   'Instructor', 'Slot', 'Room', 'Time', 'Day']
        table = prettytable.PrettyTable(headers)
        for group in schedule._groups:
            sec = group.get_section()
            for i, slot in enumerate(group.get_slots()):
                table.add_row([
                    sec.get_id() if i == 0 else '',
                    sec.get_course().get_name() if i == 0 else '',
                    sec.get_credits() if i == 0 else '',
                    sec.get_gender() if i == 0 else '',
                    slot.get_instructor().get_name() if i == 0 else '',
                    f"Slot {i+1}",
                    f"{slot.get_room().get_number()} ({slot.get_room().get_seatingCapacity()})",
                    slot.get_meetingTime().get_time(),
                    slot.get_day().get_day()
                ])
        print(table)