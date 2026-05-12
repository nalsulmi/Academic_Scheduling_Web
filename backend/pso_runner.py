import xml.etree.ElementTree as ET
import os, time, random
import schedule_maker

from schedule_maker import (Data, Course, Section, Room, Instructor, MeetingTime,
                             Department, Population, GeneticAlgorithm, DisplayMgr, Day)

OBJECTIVE_UNIVERSITY = "university"
OBJECTIVE_INSTRUCTOR = "instructor"
OBJECTIVE_STUDENT    = "student"
CURRENT_OBJECTIVE    = OBJECTIVE_UNIVERSITY


def calculate_fitness_multi(schedule_self):
    HARD = 1.0
    SOFT = 0.1
    conflicts = 0.0
    classes   = schedule_self._classes

    instructor_days     = {}
    instructor_slots    = {}
    instructor_workload = {}
    room_usage          = {}
    student_days        = {}

    instructor_hours = {}   # actual teaching hours (in credits)
    for cls in classes:
        iid      = cls.get_instructor().get_id()
        rid      = cls.get_room().get_number()
        level    = cls.get_section().get_level()
        gender   = cls.get_section().get_gender()
        day      = cls.get_day().get_day()
        slot_idx = schedule_maker.SLOT_ORDER.get(cls.get_meetingTime().get_time(), 0)
        credits  = cls.get_section().get_credits()

        instructor_workload[iid] = instructor_workload.get(iid, 0) + 1
        instructor_hours[iid]    = instructor_hours.get(iid, 0) + credits
        room_usage[rid]          = room_usage.get(rid, 0) + 1
        instructor_days.setdefault(iid, set()).add(day)
        instructor_slots.setdefault(iid, []).append((day, slot_idx))
        student_days.setdefault((level, gender), set()).add(day)

    last_slot = max(schedule_maker.SLOT_ORDER.values()) if schedule_maker.SLOT_ORDER else 99

    # ── Hard Constraints ──
    course_schedule_map = {}
    for cls in classes:
        cid = cls.get_section().get_course().get_id()
        key = (cls.get_day().get_day(), cls.get_meetingTime().get_time())
        course_schedule_map.setdefault(cid, []).append(key)

    for i in range(len(classes)):
        ci    = classes[i]
        sec_i = ci.get_section()

        # HC4: Room capacity
        if ci.get_room().get_seatingCapacity() < sec_i.get_enrolled():
            conflicts += HARD

        # HC5: Prayer time
        if ci.get_meetingTime().get_time() in schedule_maker.PRAYER_SLOTS:
            conflicts += HARD

        # HC6: Gender separation
        room_num = ci.get_room().get_number()
        if sec_i.get_gender() == 'Female' and room_num in schedule_maker.MALE_ROOMS:
            conflicts += HARD
        if sec_i.get_gender() == 'Male' and room_num in schedule_maker.FEMALE_ROOMS:
            conflicts += HARD

        # HC7: Prerequisites — section and its prerequisite must not overlap in time
        prereqs = sec_i.get_course().get_prerequisites()
        if prereqs:
            my_key = (ci.get_day().get_day(), ci.get_meetingTime().get_time())
            for prereq_id in prereqs:
                if prereq_id in course_schedule_map:
                    if my_key in course_schedule_map[prereq_id]:
                        conflicts += HARD

        for j in range(i + 1, len(classes)):
            cj    = classes[j]
            sec_j = cj.get_section()
            same_slot = (ci.get_meetingTime() == cj.get_meetingTime() and
                         ci.get_day()         == cj.get_day())
            if same_slot:
                # HC1
                if ci.get_instructor() == cj.get_instructor():
                    conflicts += HARD
                # HC2
                if ci.get_room() == cj.get_room():
                    conflicts += HARD
                # HC3
                same_level  = sec_i.get_level()  == sec_j.get_level()
                same_gender = sec_i.get_gender() == sec_j.get_gender()
                same_course = sec_i.get_course().get_id() == sec_j.get_course().get_id()
                both_labs   = sec_i.get_is_lab() and sec_j.get_is_lab()
                if same_level and same_gender and not same_course and not both_labs:
                    conflicts += HARD

    # SC5: Instructor hours balance
    active_insts = [i for i in schedule_maker.data.get_instructors()
                    if i.get_id() in instructor_hours]
    if active_insts:
        avg_hrs = sum(instructor_hours.values()) / len(active_insts)
        for inst in active_insts:
            actual = instructor_hours.get(inst.get_id(), 0)
            if actual < avg_hrs * 0.5:
                conflicts += SOFT * (avg_hrs * 0.5 - actual)

    # ── Soft Constraints by Objective ──
    obj = CURRENT_OBJECTIVE

    if obj == OBJECTIVE_UNIVERSITY:
        # SC1: Room utilization — penalize rooms used less than 10%
        num_slots = len(schedule_maker.data.get_days()) * len(schedule_maker.data.get_meetingTimes())
        for rid, used in room_usage.items():
            util = used / num_slots
            if util < 0.1:
                conflicts += SOFT * 0.5

        # SC2: room-student fit
        for cls in classes:
            capacity = cls.get_room().get_seatingCapacity()
            enrolled = cls.get_section().get_enrolled()
            if enrolled > 0 and capacity > enrolled * 2:
                ratio = capacity / enrolled
                conflicts += SOFT * 0.5 * min(ratio / 2, 2.0)       

        # SC3: Workload balance
        if len(instructor_hours) > 1:
            avg_h = sum(instructor_hours.values()) / len(instructor_hours)
            for hrs in instructor_hours.values():
                if hrs > avg_h * 2:
                    conflicts += SOFT

        # SC4: Consecutive sections
        course_day_slots = {}
        for cls in classes:
            cid = cls.get_section().get_course().get_id()
            day = cls.get_day().get_day()
            idx = schedule_maker.SLOT_ORDER.get(cls.get_meetingTime().get_time(), 0)
            course_day_slots.setdefault((cid, day), []).append(idx)
        for slots in course_day_slots.values():
            if len(slots) > 1:
                slots.sort()
                for k in range(len(slots) - 1):
                    gap = slots[k+1] - slots[k]
                    if gap > 1:
                        conflicts += SOFT * 0.3 * gap

    elif obj == OBJECTIVE_INSTRUCTOR:
        for iid, days in instructor_days.items():
            if len(days) > 3:
                conflicts += SOFT * (len(days) - 3)
        for iid, slot_list in instructor_slots.items():
            by_day = {}
            for (day, idx) in slot_list:
                by_day.setdefault(day, []).append(idx)
            for slots in by_day.values():
                slots.sort()
                for k in range(len(slots) - 1):
                    gap = slots[k+1] - slots[k]
                    if gap > 1:
                        conflicts += SOFT * gap
        if len(instructor_hours) > 1:
            avg_h = sum(instructor_hours.values()) / len(instructor_hours)
            for hrs in instructor_hours.values():
                if hrs > avg_h * 2:
                    conflicts += SOFT

    elif obj == OBJECTIVE_STUDENT:
        for (level, gender), days in student_days.items():
            if len(days) > 3:
                conflicts += SOFT * (len(days) - 3)
        level_slots = {}
        for cls in classes:
            sec  = cls.get_section()
            key  = (sec.get_level(), sec.get_gender(), cls.get_day().get_day())
            idx  = schedule_maker.SLOT_ORDER.get(cls.get_meetingTime().get_time(), 0)
            level_slots.setdefault(key, []).append(idx)
        for slots in level_slots.values():
            slots.sort()
            for k in range(len(slots) - 1):
                gap = slots[k+1] - slots[k]
                if gap > 1:
                    conflicts += SOFT * gap
        for cls in classes:
            idx = schedule_maker.SLOT_ORDER.get(cls.get_meetingTime().get_time(), 0)
            if idx == last_slot:
                conflicts += SOFT
            elif idx == last_slot - 1:
                conflicts += SOFT * 0.5

    schedule_self._numbOfConflicts = conflicts
    return 1.0 / (1.0 + conflicts)


schedule_maker.Schedule.calculate_fitness = calculate_fitness_multi

def count_hard_soft(schedule):
    """Returns detailed breakdown of hard and soft conflicts."""
    classes = schedule._classes
    
    hc1_instructor = 0  
    hc2_room       = 0  
    hc3_student    = 0  
    hc4_capacity   = 0  
    hc5_prayer     = 0  
    hc6_gender     = 0  
    hc7_prereq     = 0  

    course_schedule_map = {}
    for cls in classes:
        cid = cls.get_section().get_course().get_id()
        key = (cls.get_day().get_day(), cls.get_meetingTime().get_time())
        course_schedule_map.setdefault(cid, []).append(key)

    for i in range(len(classes)):
        ci    = classes[i]
        sec_i = ci.get_section()

        if ci.get_room().get_seatingCapacity() < sec_i.get_enrolled():
            hc4_capacity += 1

        if ci.get_meetingTime().get_time() in schedule_maker.PRAYER_SLOTS:
            hc5_prayer += 1

        room_num = ci.get_room().get_number()
        if sec_i.get_gender() == 'Female' and room_num in schedule_maker.MALE_ROOMS:
            hc6_gender += 1
        if sec_i.get_gender() == 'Male' and room_num in schedule_maker.FEMALE_ROOMS:
            hc6_gender += 1

        prereqs = sec_i.get_course().get_prerequisites()
        if prereqs:
            my_key = (ci.get_day().get_day(), ci.get_meetingTime().get_time())
            for prereq_id in prereqs:
                if prereq_id in course_schedule_map:
                    if my_key in course_schedule_map[prereq_id]:
                        hc7_prereq += 1

        for j in range(i + 1, len(classes)):
            cj    = classes[j]
            sec_j = cj.get_section()
            same_slot = (ci.get_meetingTime() == cj.get_meetingTime() and
                         ci.get_day()         == cj.get_day())
            if same_slot:
                if ci.get_instructor() == cj.get_instructor():
                    hc1_instructor += 1
                if ci.get_room() == cj.get_room():
                    hc2_room += 1
                if (sec_i.get_level()  == sec_j.get_level() and
                    sec_i.get_gender() == sec_j.get_gender() and
                    sec_i.get_course().get_id() != sec_j.get_course().get_id() and
                    not (sec_i.get_is_lab() and sec_j.get_is_lab())):
                    hc3_student += 1

    total_hard = hc1_instructor + hc2_room + hc3_student + hc4_capacity + hc5_prayer + hc6_gender + hc7_prereq
    total_soft = max(0, schedule.get_numbOfConflicts() - total_hard)

    print(f"    ── Hard Conflicts ({total_hard}) ──")
    if hc1_instructor: print(f"       HC1 Instructor double-booking : {hc1_instructor}")
    if hc2_room:       print(f"       HC2 Room double-booking        : {hc2_room}")
    if hc3_student:    print(f"       HC3 Student group conflict      : {hc3_student}")
    if hc4_capacity:   print(f"       HC4 Room capacity               : {hc4_capacity}")
    if hc5_prayer:     print(f"       HC5 Prayer time violation       : {hc5_prayer}")
    if hc6_gender:     print(f"       HC6 Gender separation           : {hc6_gender}")
    if hc7_prereq:     print(f"       HC7 Prerequisite overlap        : {hc7_prereq}")
    if total_hard == 0: print(f"       ✅ No hard conflicts!")
    print(f"    ── Soft Conflicts ({total_soft:.2f}) ──")
    print(f"       SC: Preferences/Gaps/Balance    : {total_soft:.2f}")

    return total_hard, total_soft

# ============================================================
# ImamuData
# ============================================================
class ImamuData(Data):
    def __init__(self, xml_file, max_sections=None, max_rooms=None):
        super().__init__()
        path = os.path.join(os.path.dirname(os.path.abspath(__file__)), xml_file)
        if not os.path.exists(path):
            raise FileNotFoundError(f"Not found: {path}")
        root = ET.parse(path).getroot()
        self._load_times_and_days(root)
        self._load_rooms(root, max_rooms)
        self._load_instructors(root)
        self._student_enrolled = self._load_students(root)
        self._load_courses_and_sections(root, max_sections)
        self._build_depts()
        self._validate()

    def _load_times_and_days(self, root):
        ts = root.find('TimeSlots')
        for d in ts.find('WorkingDays').findall('Day'):
            self._days.append(Day(d.get('code', d.text.strip()[:3].upper())))

        idx = 0
        prayer_labels = []
        for p in ts.find('DailyPeriods').findall('Period'):
            start = p.find('StartTime').text.strip()
            end   = p.find('EndTime').text.strip()
            label = f"{start}-{end}"
            if p.get('type') == 'Prayer':
                prayer_labels.append(label)
            else:
                self._meetingTimes.append(MeetingTime(label))
                schedule_maker.SLOT_ORDER[label] = idx
                idx += 1

        schedule_maker.PRAYER_SLOTS = set(prayer_labels)

        all_periods = ts.find('DailyPeriods').findall('Period')
        consecutive = []
        for i in range(len(all_periods) - 1):
            curr = all_periods[i]
            nxt  = all_periods[i + 1]
            if curr.get('type') == 'Class' and nxt.get('type') == 'Class':
                cl = f"{curr.find('StartTime').text.strip()}-{curr.find('EndTime').text.strip()}"
                nl = f"{nxt.find('StartTime').text.strip()}-{nxt.find('EndTime').text.strip()}"
                consecutive.append((cl, nl))
        schedule_maker.CONSECUTIVE_PAIRS = consecutive

        print(f"Days       : {[d.get_day() for d in self._days]}")
        print(f"Slots      : {len(self._meetingTimes)} class slots (from XML)")
        print(f"Prayer     : {' | '.join(prayer_labels)}")
        print(f"Consecutive: {len(consecutive)} valid pairs")

    def _load_rooms(self, root, max_rooms=None):
        for bldg in root.find('Campus').findall('Building'):
            gender   = bldg.get('gender', '')
            rooms_el = bldg.find('Rooms')
            if rooms_el is None:
                continue
            for r in rooms_el.findall('Room') + rooms_el.findall('Lab'):
                rid  = r.get('id')
                cap  = int(r.get('capacity', 30))
                room = Room(rid, cap, gender)
                self._rooms.append(room)
                if gender == 'Male':
                    schedule_maker.MALE_ROOMS.append(rid)
                else:
                    schedule_maker.FEMALE_ROOMS.append(rid)
        print(f"Rooms : {len(self._rooms)} "
              f"({len(schedule_maker.MALE_ROOMS)} M / {len(schedule_maker.FEMALE_ROOMS)} F)")

    def _load_instructors(self, root):
        for grp in root.find('Faculty'):
            for p in grp.findall('Professor'):
                n_el = p.find('n') or p.find('Name')
                name = n_el.text.strip() if n_el is not None else p.get('id')
                inst = Instructor(p.get('id'), name)
                inst._gender     = p.get('gender', 'Male')
                inst._department = p.get('department', '')

                th = p.find('TeachingHours')
                inst._min_hours = int(th.text.strip()) if th is not None else 12
                inst._max_hours = inst._min_hours
                inst._max_load = inst._max_hours
                inst._min_load = 0  

                self._instructors.append(inst)
        print(f"Instructors: {len(self._instructors)} (hours-based load)")

    def _load_students(self, root):
        students_el = root.find('Students')
        if students_el is None:
            return {}

        student_data = {}   

        for dept_el in students_el.findall('Department'):
            dept_name = dept_el.get('name')
            for lv_el in dept_el.findall('Level'):
                for s_el in lv_el.findall('Student'):
                    gender  = s_el.get('gender')
                    sid     = s_el.get('id')
                    comp_el = s_el.find('CompletedCourses')
                    completed = set(comp_el.text.split(',')) if (comp_el is not None and comp_el.text) else set()
                    student_data[(dept_name, gender, sid)] = completed

        total = len(student_data)
        print(f"Students: {total} loaded")
        return student_data

    def _compute_enrolled(self, dept_name, gender, course_id):
        if not self._student_enrolled:
            return None
        return sum(
            1 for (d, g, sid), completed in self._student_enrolled.items()
            if d == dept_name and g == gender and course_id not in completed
        )

    def _load_courses_and_sections(self, root, max_sections):
        male_inst   = [i for i in self._instructors if i._gender == 'Male']
        female_inst = [i for i in self._instructors if i._gender == 'Female']
        count       = 0

        prereq_map = {}
        for dept_el in root.find('AcademicProgram').findall('Department'):
            for course_el in dept_el.findall('Course'):
                cid     = course_el.get('id')
                pre_el  = course_el.find('Prerequisites')
                pre_txt = pre_el.text.strip() if pre_el is not None and pre_el.text else None
                if pre_txt and pre_txt.lower() != 'none':
                    prereq_map[cid] = [p.strip() for p in pre_txt.split(',')]
                else:
                    prereq_map[cid] = []

        all_courses_data = []
        for dept_el in root.find('AcademicProgram').findall('Department'):
            dept_name = dept_el.get('name', 'Unknown')
            for course_el in dept_el.findall('Course'):
                cid     = course_el.get('id')
                level   = int(course_el.get('level', 1))
                credits = int(course_el.get('credits', 3))
                n_el    = course_el.find('Name')
                cname   = n_el.text.strip() if n_el is not None else cid
                t_el    = course_el.find('Type')
                is_lab  = t_el is not None and 'lab' in t_el.text.lower()
                secs_el = course_el.find('Sections')
                if secs_el is None:
                    continue
                course_obj = Course(
                    course_id=cid, name=cname, level=level,
                    is_lab=is_lab, dept_name=dept_name, credits=credits,
                    prerequisites=prereq_map.get(cid, [])
                )
                self._courses.append(course_obj)
                all_courses_data.append((dept_name, course_obj,
                                         secs_el.findall('Section')))

        round_idx = 0
        while max_sections is None or count < max_sections:
            added_this_round = 0
            for dept_name, course_obj, sections in all_courses_data:
                if max_sections and count >= max_sections:
                    break
                if round_idx >= len(sections):
                    continue  
                sec_el     = sections[round_idx]
                sec_id     = sec_el.get('id')
                sec_gender = sec_el.get('gender', 'Male')
                cap_el     = sec_el.find('Capacity')
                capacity   = int(cap_el.text.strip()) if cap_el is not None else 40

                total_eligible = self._compute_enrolled(dept_name, sec_gender, course_obj.get_id())
                num_secs       = max(1, sum(1 for s in sections if s.get('gender') == sec_gender))
                enrolled       = max(5, (total_eligible or 20) // num_secs)
                enrolled       = min(enrolled, capacity)

                pool = [i for i in (male_inst if sec_gender == 'Male' else female_inst)
                        if i._department == dept_name]
                if not pool:
                    pool = male_inst if sec_gender == 'Male' else female_inst
                if not pool:
                    pool = self._instructors

                self._sections.append(Section(
                    section_id=sec_id, course=course_obj,
                    gender=sec_gender, enrolled=enrolled,
                    capacity=capacity, eligible_instructors=pool
                ))
                count += 1
                added_this_round += 1

            if added_this_round == 0:
                break  
            round_idx += 1

        print(f"Courses : {len(self._courses)} (with prerequisites)")
        print(f"Sections: {len(self._sections)}")

        if self._instructors and self._courses:
            avg_credits = sum(c.get_credits() for c in self._courses) / len(self._courses)
            for inst in self._instructors:
                inst._min_load = max(0, int(inst._min_hours / avg_credits))
            print(f"Min loads: hours-based (avg_credits={avg_credits:.1f})")

    def _build_depts(self):
        depts_map = {}
        for sec in self._sections:
            key = f"{sec.get_dept_name()}_{'M' if sec.get_gender() == 'Male' else 'F'}"
            depts_map.setdefault(key, []).append(sec)
        for name, sections in depts_map.items():
            self._depts.append(Department(name, sections))
        print(f"Depts   : {len(self._depts)}")

    def _validate(self):
        total_slots = len(self._rooms) * len(self._meetingTimes) * len(self._days)
        ok = "OK" if len(self._sections) <= total_slots else "WARNING: OVERLOADED"
        print(f"Slots   : {total_slots} -> {ok}\n")


# ============================================================
# PSO Runner
# ============================================================
def _run_pso(label, objective, data, swarm_size, mutation_rate, top_n=1):
    """Returns the best top_n schedules using Particle Swarm Optimization (PSO)"""
    global CURRENT_OBJECTIVE
    CURRENT_OBJECTIVE = objective
    schedule_maker.data = data
    
    MAX_STAGNATION = 3000
    MAX_TIME       = 1000
    MAX_GENS       = 10000

    print(f"\n{'='*60}")
    print(f"  {label} (PSO) (top {top_n})")
    print(f"{'='*60}")

    best_schedules = []

    for run in range(top_n):
        # Initialize Swarm
        particles = [schedule_maker.Schedule().initialize() for _ in range(swarm_size)]
        
        # Track personal bests using the new Group State method
        pbest_states = [p.extract_group_state() for p in particles]
        pbest_fitnesses = [p.get_fitness() for p in particles]
        
        # Track global best
        gbest_state = None
        gbest_fitness = -1.0
        
        # Set initial gbest
        for i, p in enumerate(particles):
            fit = pbest_fitnesses[i]
            if fit > gbest_fitness:
                gbest_fitness = fit
                gbest_state = pbest_states[i]

        gen = 0
        stagnation = 0
        last_best_f = -1.0
        t0 = time.time()

        print(f"  Run {run+1}/{top_n}")

        while gbest_fitness < 1.0:
            gen += 1
            
            # Update Swarm Particles
            for i, p in enumerate(particles):
                current_state = p.extract_group_state()
                new_state = []
                
                # We need a random schedule to source random traits (Inertia/Mutation)
                rand_sch = schedule_maker.Schedule().initialize()
                rand_state = rand_sch.extract_group_state()
                
                # Update positions discretely GROUP-by-GROUP
                for g_idx in range(len(current_state)):
                    r = random.random()
                    
                    if r < mutation_rate:
                        # Exploration factor (Randomization)
                        new_state.append(rand_state[g_idx])
                    elif r < mutation_rate + (1.0 - mutation_rate) / 2.0:
                        # Cognitive factor (Personal Best / pbest)
                        new_state.append(pbest_states[i][g_idx])
                    else:
                        # Social factor (Global Best / gbest)
                        new_state.append(gbest_state[g_idx])
                        
                # Apply the newly calculated group state directly to the schedule 
                p.apply_group_state(new_state)
                fit = p.get_fitness() # Now properly recalculates due to flag_state_changed()
                
                # Update Personal Best
                if fit > pbest_fitnesses[i]:
                    pbest_fitnesses[i] = fit
                    pbest_states[i] = new_state
                    
                # Update Global Best
                if fit > gbest_fitness:
                    gbest_fitness = fit
                    gbest_state = new_state
            
            # Check optimal conflict rate to measure stagnation
            _tmp = schedule_maker.Schedule().initialize()
            _tmp.apply_group_state(gbest_state)
            _tmp.get_fitness()
            best_c = _tmp.get_numbOfConflicts()
        
                    
            stagnation = 0 if gbest_fitness > last_best_f else stagnation + 1
            last_best_f = max(gbest_fitness, last_best_f)
            
            if gen % 100 == 0 or gbest_fitness >= 1.0:
                print(f"    Gen {gen:5d} | Conflicts: {best_c:6.2f} | Fitness: {gbest_fitness:.4f} | {time.time()-t0:.1f}s")
            
            if gbest_fitness >= 1.0: break
            if stagnation >= MAX_STAGNATION: print("    Stopped: stagnation"); break
            if time.time() - t0 > MAX_TIME:  print("    Stopped: time limit"); break
            if gen >= MAX_GENS:              print("    Stopped: max gens");   break

        # Reconstruct the optimal final schedule
        final = schedule_maker.Schedule().initialize()
        final.apply_group_state(gbest_state)
        final.get_fitness() # ensures internal constraints are generated purely off the final state
        
        elapsed = time.time() - t0
        status  = "OPTIMAL ✓" if final.get_fitness() >= 1.0 else f"{final.get_numbOfConflicts():.2f} conflicts"
        print(f"    Result: {status} | Time: {elapsed:.2f}s | Gens: {gen}")
        hard, soft = count_hard_soft(final)
        print(f"    Hard: {hard} | Soft: {soft:.2f}")
        best_schedules.append(final)

    return best_schedules


# ============================================================
# Main
# ============================================================
def run_all_schedules(max_sections=None, max_rooms=None, pop_size=100, mutation_rate=0.1,
                      xml_file="university.xml", top_n=3):
    print("\n" + "="*60)
    print(f"  IMAMU — Top {top_n} Schedules per Objective (PSO)")
    print("="*60 + "\n")

    data = ImamuData(xml_file, max_sections=max_sections)

    results = {
        "university": _run_pso("University-Optimized", OBJECTIVE_UNIVERSITY, data, pop_size, mutation_rate, top_n),
        "instructor": _run_pso("Instructor-Optimized", OBJECTIVE_INSTRUCTOR, data, pop_size, mutation_rate, top_n),
        "student":    _run_pso("Student-Optimized",    OBJECTIVE_STUDENT,    data, pop_size, mutation_rate, top_n),
    }

    display = DisplayMgr()
    obj_labels = {
        "university": "University-Optimized",
        "instructor": "Instructor-Optimized",
        "student":    "Student-Optimized",
    }
    for obj, schedules in results.items():
        for rank, sched in enumerate(schedules, 1):
            print(f"\n{'#'*65}")
            print(f"  {obj_labels[obj]} — Rank #{rank}")
            print(f"  Conflicts: {sched.get_numbOfConflicts():.2f}  |  Fitness: {sched.get_fitness():.4f}")
            print(f"{'#'*65}\n")
            display.print_schedule_as_table(sched)

    print("\n" + "="*60)
    print(f"  Done. {top_n * 3} schedules generated ({top_n} per objective).")
    print("="*60)
    return results


def quick_test():
    return run_all_schedules(max_sections=30, pop_size=15, mutation_rate=0.2)

def medium_run():
    return run_all_schedules(max_sections=60, pop_size=50, mutation_rate=0.2)

def full_run():
    return run_all_schedules(pop_size=100, mutation_rate=0.1)


if __name__ == "__main__":
    medium_run()