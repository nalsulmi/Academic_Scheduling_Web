import React, { useState, useEffect, useCallback } from 'react';
import { useAuth } from '../contexts/AuthContext';
import { courseAPI, scheduleAPI, dataAPI } from '../services/api';
import ScheduleCalendar from '../components/ScheduleCalendar';

export default function AdminDashboard() {
  const { user, logout } = useAuth();
  const [activePage, setActivePage] = useState('generate');
  const [courses, setCourses] = useState([]);
  const [departments, setDepartments] = useState([]);
  const [scheduleResults, setScheduleResults] = useState([]);
  const [selectedTab, setSelectedTab] = useState(0);
  const [generating, setGenerating] = useState(false);
  const [algorithm, setAlgorithm] = useState('GA');
  const [objective, setObjective] = useState('university');
  const [timeSlots, setTimeSlots] = useState([]);
  const [msg, setMsg] = useState('');

  // Filters
  const [filterGender, setFilterGender] = useState('');       // 'Male' | 'Female' | ''
  const [filterDept, setFilterDept] = useState('');
  const [filterDay, setFilterDay] = useState('');
  const [filterInstructor, setFilterInstructor] = useState('');
  const [filterInstructorInput, setFilterInstructorInput] = useState('');

  const loadData = useCallback(async () => {
    try {
      const [coursesRes, deptRes, tsRes] = await Promise.all([
        courseAPI.list(),
        dataAPI.departments(),
        dataAPI.timeslots(),
      ]);
      setCourses(coursesRes.data);
      setDepartments(deptRes.data);
      setTimeSlots(tsRes.data.filter(t => t.slot_type === 'Class'));
    } catch (err) { console.error(err); }
  }, []);

  useEffect(() => { loadData(); }, [loadData]);

  // Generate full university schedule (all courses, both genders)
  const handleGenerate = async () => {
    setGenerating(true);
    try {
      const allCourseIds = courses.map(c => c.id);
      const res = await scheduleAPI.generate({
        selected_course_ids: allCourseIds,
        algorithm,
        objective,
        preferred_gender: null, // show all genders
      });
      setScheduleResults(res.data);
      setSelectedTab(0);
      setFilterGender('');
      setFilterDept('');
      setFilterDay('');
      setFilterInstructor('');
      setFilterInstructorInput('');
      setActivePage('schedule');
    } catch (err) {
      setMsg(err.response?.data?.detail || 'Generation failed');
      setTimeout(() => setMsg(''), 3000);
    } finally {
      setGenerating(false);
    }
  };

  // Apply all active filters to slots
  const getFilteredSlots = (slots) => {
    return slots.filter(slot => {
      if (filterGender && slot.gender !== filterGender) return false;
      if (filterDept && slot.department !== filterDept) return false;
      if (filterDay && slot.day !== filterDay) return false;
      if (filterInstructor && !slot.instructor_name?.toLowerCase().includes(filterInstructor.toLowerCase())) return false;
      return true;
    });
  };

  // Unique values for filter dropdowns
  const getUniqueValues = (slots, key) => {
    return [...new Set(slots.map(s => s[key]).filter(Boolean))].sort();
  };

  const currentResult = scheduleResults[selectedTab];
  const allSlots = currentResult?.slots || [];
  const filteredSlots = getFilteredSlots(allSlots);

  const uniqueDays = getUniqueValues(allSlots, 'day');
  const uniqueDepts = getUniqueValues(allSlots, 'department');
  const uniqueInstructors = getUniqueValues(allSlots, 'instructor_name');

  // Stats
  const maleSlots = allSlots.filter(s => s.gender === 'Male').length;
  const femaleSlots = allSlots.filter(s => s.gender === 'Female').length;

  return (
    <div className="dashboard">
      <aside className="sidebar">
        <div className="sidebar-header">
          <h2>IMAMU Scheduler</h2>
          <span className="role-badge" style={{ background: '#c9a84c', color: '#1e3a5f' }}>Admin</span>
          <div style={{ marginTop: 8, fontSize: '0.8rem', opacity: 0.7 }}>{user.full_name}</div>
        </div>
        <nav className="sidebar-nav">
          <button className={`nav-item ${activePage === 'generate' ? 'active' : ''}`} onClick={() => setActivePage('generate')}>
            Generate Schedule
          </button>
          {scheduleResults.length > 0 && (
            <button className={`nav-item ${activePage === 'schedule' ? 'active' : ''}`} onClick={() => setActivePage('schedule')}>
              View Results
            </button>
          )}
        </nav>
        <div class="sidebar-footer">
          <button className="nav-item" onClick={logout}>Sign Out</button>
        </div>
      </aside>

      <main className="main-content">
        {msg && (
          <div className="error-msg" style={{ marginBottom: 16, background: '#fef2f2', color: '#dc2626' }}>
            {msg}
          </div>
        )}

        {generating && (
          <div className="generating-overlay">
            <div className="big-spinner"></div>
            <p>Generating optimal schedules using {algorithm}...</p>
            <p style={{ fontSize: '0.85rem', opacity: 0.7, marginTop: 8 }}>This may take a moment</p>
          </div>
        )}

        {/* ── Generate ── */}
        {activePage === 'generate' && (
          <>
            <div className="page-header"><h1>Generate University Schedule</h1></div>
            <div className="card">
              <h3 style={{ marginBottom: 16 }}>Algorithm</h3>
              <div className="algo-selector">
                <button className={`algo-btn ${algorithm === 'GA' ? 'active' : ''}`} onClick={() => setAlgorithm('GA')}>
                  Genetic Algorithm (GA)
                </button>
                <button className={`algo-btn ${algorithm === 'PSO' ? 'active' : ''}`} onClick={() => setAlgorithm('PSO')}>
                  Particle Swarm (PSO)
                </button>
              </div>

              <h3 style={{ marginBottom: 12, marginTop: 20 }}>Optimization Objective</h3>
              <div className="algo-selector">
                <button className={`algo-btn ${objective === 'university' ? 'active' : ''}`} onClick={() => setObjective('university')}>University</button>
                <button className={`algo-btn ${objective === 'instructor' ? 'active' : ''}`} onClick={() => setObjective('instructor')}>Instructor</button>
                <button className={`algo-btn ${objective === 'student' ? 'active' : ''}`} onClick={() => setObjective('student')}>Student</button>
                <button className={`algo-btn ${objective === 'all' ? 'active' : ''}`} onClick={() => setObjective('all')}>All Three</button>
              </div>

              <div style={{ marginTop: 24 }}>
                <p style={{ fontSize: '0.9rem', color: 'var(--text-secondary)', marginBottom: 16 }}>
                  Generates the complete university schedule including all departments and both genders.
                </p>
                <button className="btn btn-primary" onClick={handleGenerate} disabled={generating || courses.length === 0}>
                  {generating ? <><span className="spinner"></span> Generating...</> : 'Generate Full Schedule'}
                </button>
              </div>
            </div>
          </>
        )}

        {/* ── View Results ── */}
        {activePage === 'schedule' && scheduleResults.length > 0 && (
          <>
            <div className="page-header"><h1>University Schedule</h1></div>

            {/* Stats */}
            <div className="stats-grid" style={{ marginBottom: 20 }}>
              <div className="stat-card">
                <div className="stat-value">{allSlots.length}</div>
                <div className="stat-label">Total Slots</div>
              </div>
              <div className="stat-card">
                <div className="stat-value" style={{ color: '#1e3a5f' }}>{maleSlots}</div>
                <div className="stat-label">Male Slots</div>
              </div>
              <div className="stat-card">
                <div className="stat-value" style={{ color: '#7c3aed' }}>{femaleSlots}</div>
                <div className="stat-label">Female Slots</div>
              </div>
              <div className="stat-card">
                <div className="stat-value">{filteredSlots.length}</div>
                <div className="stat-label">Showing</div>
              </div>
            </div>

            {/* Schedule tabs */}
            <div className="schedule-tabs">
              {scheduleResults.map((result, idx) => (
                <button key={idx} className={`schedule-tab ${selectedTab === idx ? 'active' : ''}`} onClick={() => setSelectedTab(idx)}>
                  <div className="tab-label">{result.label}</div>
                  <div className="tab-fitness">Fitness: {result.fitness} | Conflicts: {result.conflicts}</div>
                </button>
              ))}
            </div>

            <div className="card">
              <div className="card-header">
                <div>
                  <h3>{currentResult?.label}</h3>
                  <p style={{ fontSize: '0.85rem', color: 'var(--text-secondary)' }}>{currentResult?.description}</p>
                </div>
              </div>

              {/* Filters row */}
              <div style={{
                display: 'flex', flexWrap: 'wrap', gap: 10, marginBottom: 16,
                padding: '12px 16px', background: 'var(--bg-table-header)',
                borderRadius: 8, border: '1px solid var(--border-color)',
                alignItems: 'center',
              }}>
                {/* Gender filter */}
                <div style={{ display: 'flex', alignItems: 'center', gap: 6 }}>
                  <span style={{ fontSize: '0.82rem', fontWeight: 600, color: 'var(--text-secondary)' }}>Gender:</span>
                  <div style={{ display: 'flex', gap: 4 }}>
                    {['', 'Male', 'Female'].map(g => (
                      <button key={g} onClick={() => setFilterGender(g)} style={{
                        padding: '4px 10px', borderRadius: 6, border: '1px solid var(--border-color)',
                        background: filterGender === g ? '#1e3a5f' : 'var(--bg-card)',
                        color: filterGender === g ? '#fff' : 'var(--text-primary)',
                        fontSize: '0.8rem', cursor: 'pointer', fontWeight: 500,
                      }}>
                        {g || 'All'}
                      </button>
                    ))}
                  </div>
                </div>

                {/* Department filter */}
                <div style={{ display: 'flex', alignItems: 'center', gap: 6 }}>
                  <span style={{ fontSize: '0.82rem', fontWeight: 600, color: 'var(--text-secondary)' }}>Dept:</span>
                  <select value={filterDept} onChange={e => setFilterDept(e.target.value)} style={{
                    padding: '5px 10px', borderRadius: 6, border: '1px solid var(--input-border)',
                    background: 'var(--input-bg)', color: 'var(--text-primary)', fontSize: '0.82rem',
                  }}>
                    <option value="">All</option>
                    {uniqueDepts.map(d => <option key={d} value={d}>{d}</option>)}
                  </select>
                </div>

                {/* Day filter */}
                <div style={{ display: 'flex', alignItems: 'center', gap: 6 }}>
                  <span style={{ fontSize: '0.82rem', fontWeight: 600, color: 'var(--text-secondary)' }}>Day:</span>
                  <select value={filterDay} onChange={e => setFilterDay(e.target.value)} style={{
                    padding: '5px 10px', borderRadius: 6, border: '1px solid var(--input-border)',
                    background: 'var(--input-bg)', color: 'var(--text-primary)', fontSize: '0.82rem',
                  }}>
                    <option value="">All</option>
                    {uniqueDays.map(d => <option key={d} value={d}>{d}</option>)}
                  </select>
                </div>

                {/* Instructor filter */}
                <div style={{ display: 'flex', alignItems: 'center', gap: 6, flex: 1, minWidth: 200 }}>
                  <span style={{ fontSize: '0.82rem', fontWeight: 600, color: 'var(--text-secondary)', whiteSpace: 'nowrap' }}>Instructor:</span>
                  <input
                    type="text"
                    placeholder="Search..."
                    value={filterInstructorInput}
                    onChange={e => { setFilterInstructorInput(e.target.value); setFilterInstructor(e.target.value); }}
                    style={{
                      flex: 1, padding: '5px 10px', borderRadius: 6,
                      border: '1px solid var(--input-border)',
                      background: 'var(--input-bg)', color: 'var(--text-primary)',
                      fontSize: '0.82rem', outline: 'none',
                    }}
                    list="admin-instructor-list"
                  />
                  <datalist id="admin-instructor-list">
                    {uniqueInstructors.map(n => <option key={n} value={n} />)}
                  </datalist>
                </div>

                {/* Reset button */}
                {(filterGender || filterDept || filterDay || filterInstructor) && (
                  <button className="btn btn-outline btn-sm" onClick={() => {
                    setFilterGender(''); setFilterDept(''); setFilterDay('');
                    setFilterInstructor(''); setFilterInstructorInput('');
                  }}>
                    Reset Filters
                  </button>
                )}
              </div>

              {/* Result count */}
              <div style={{ marginBottom: 12, fontSize: '0.83rem', color: 'var(--text-secondary)' }}>
                Showing <strong style={{ color: 'var(--text-primary)' }}>{filteredSlots.length}</strong> of {allSlots.length} slots
              </div>

              <ScheduleCalendar slots={filteredSlots} timeSlots={timeSlots} />
            </div>
          </>
        )}
      </main>
    </div>
  );
}
