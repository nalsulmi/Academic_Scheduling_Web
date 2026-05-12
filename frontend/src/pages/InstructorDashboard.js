import React, { useState, useEffect, useCallback } from 'react';
import { useAuth } from '../contexts/AuthContext';
import { courseAPI, scheduleAPI, dataAPI } from '../services/api';
import ScheduleCalendar from '../components/ScheduleCalendar';

export default function InstructorDashboard() {
  const { user, logout } = useAuth();
  const [activePage, setActivePage] = useState('generate');
  const [courses, setCourses] = useState([]);
  const [scheduleResults, setScheduleResults] = useState([]);
  const [selectedTab, setSelectedTab] = useState(0);
  const [generating, setGenerating] = useState(false);
  const [algorithm, setAlgorithm] = useState('GA');
  const [objective, setObjective] = useState('instructor');
  const [timeSlots, setTimeSlots] = useState([]);
  const [msg, setMsg] = useState('');
  const [instructorFilter, setInstructorFilter] = useState('');
  const [instructorFilterInput, setInstructorFilterInput] = useState('');

  const loadData = useCallback(async () => {
    try {
      const [coursesRes, tsRes] = await Promise.all([
        courseAPI.list(),
        dataAPI.timeslots(),
      ]);
      setCourses(coursesRes.data);
      setTimeSlots(tsRes.data.filter(t => t.slot_type === 'Class'));
    } catch (err) { console.error(err); }
  }, []);

  useEffect(() => { loadData(); }, [loadData]);

  // Generate full university schedule using all available courses
  const handleGenerate = async () => {
    setGenerating(true);
    try {
      const allCourseIds = courses.map(c => c.id);
      const res = await scheduleAPI.generate({
        selected_course_ids: allCourseIds,
        algorithm,
        objective,
        preferred_gender: null,
      });
      setScheduleResults(res.data);
      setSelectedTab(0);
      setInstructorFilter('');
      setInstructorFilterInput('');
      setActivePage('schedule');
    } catch (err) {
      setMsg(err.response?.data?.detail || 'Generation failed');
      setTimeout(() => setMsg(''), 3000);
    } finally {
      setGenerating(false);
    }
  };

  // Filter slots by instructor name (partial, case-insensitive)
  const getInstructorSlots = (slots) => {
    if (!instructorFilter) return slots;
    const query = instructorFilter.toLowerCase().trim();
    return slots.filter(slot =>
      slot.instructor_name?.toLowerCase().includes(query)
    );
  };

  // Collect unique instructor names for autocomplete
  const getInstructorsInSchedule = (slots) => {
    const names = new Set(slots.map(s => s.instructor_name).filter(Boolean));
    return [...names].sort();
  };

  const currentResult = scheduleResults[selectedTab];
  const allSlots = currentResult?.slots || [];
  const filteredSlots = getInstructorSlots(allSlots);
  const instructorsInSchedule = getInstructorsInSchedule(allSlots);

  return (
    <div className="dashboard">
      <aside className="sidebar">
        <div className="sidebar-header">
          <h2>IMAMU Scheduler</h2>
          <span className="role-badge role-instructor">Instructor</span>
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
        <div className="sidebar-footer">
          <button className="nav-item" onClick={logout}>Sign Out</button>
        </div>
      </aside>

      <main className="main-content">
        {msg && (
          <div className="error-msg" style={{
            marginBottom: 16,
            background: '#fef2f2',
            color: '#dc2626',
          }}>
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

        {/* ── Generate Schedule ── */}
        {activePage === 'generate' && (
          <>
            <div className="page-header"><h1>Generate Schedule</h1></div>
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
                <button className={`algo-btn ${objective === 'instructor' ? 'active' : ''}`} onClick={() => setObjective('instructor')}>Instructor</button>
                <button className={`algo-btn ${objective === 'student' ? 'active' : ''}`} onClick={() => setObjective('student')}>Student</button>
                <button className={`algo-btn ${objective === 'university' ? 'active' : ''}`} onClick={() => setObjective('university')}>University</button>
                <button className={`algo-btn ${objective === 'all' ? 'active' : ''}`} onClick={() => setObjective('all')}>All Three</button>
              </div>

              <div style={{ marginTop: 24 }}>
                <p style={{ fontSize: '0.9rem', color: 'var(--text-secondary)', marginBottom: 16 }}>
                  Generates the full university schedule. After generation, filter by your name to view your assigned slots.
                </p>
                <button className="btn btn-primary" onClick={handleGenerate} disabled={generating || courses.length === 0}>
                  {generating ? <><span className="spinner"></span> Generating...</> : 'Generate Schedule'}
                </button>
              </div>
            </div>
          </>
        )}

        {/* ── View Results ── */}
        {activePage === 'schedule' && scheduleResults.length > 0 && (
          <>
            <div className="page-header"><h1>Generated Schedules</h1></div>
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

              {/* Instructor filter */}
              <div style={{
                display: 'flex', alignItems: 'center', gap: 10, marginBottom: 16,
                padding: '12px 16px', background: 'var(--bg-table-header)',
                borderRadius: 8, border: '1px solid var(--border-color)',
              }}>
                <span style={{ fontSize: '0.9rem', fontWeight: 600, color: 'var(--text-primary)', whiteSpace: 'nowrap' }}>
                  🔍 Filter by Instructor:
                </span>
                <input
                  type="text"
                  placeholder="Type your name (e.g. Dr. Ahmed, Ibrahim)..."
                  value={instructorFilterInput}
                  onChange={e => setInstructorFilterInput(e.target.value)}
                  onKeyDown={e => { if (e.key === 'Enter') setInstructorFilter(instructorFilterInput); }}
                  style={{
                    flex: 1, padding: '8px 14px', borderRadius: 6,
                    border: '1px solid var(--input-border)',
                    background: 'var(--input-bg)', color: 'var(--text-primary)',
                    fontSize: '0.9rem', outline: 'none',
                  }}
                  list="instructor-list"
                />
                <datalist id="instructor-list">
                  {instructorsInSchedule.map(name => <option key={name} value={name} />)}
                </datalist>
                <button className="btn btn-primary btn-sm" onClick={() => setInstructorFilter(instructorFilterInput)}>
                  Show
                </button>
                {instructorFilter && (
                  <button className="btn btn-outline btn-sm" onClick={() => { setInstructorFilter(''); setInstructorFilterInput(''); }}>
                    Clear
                  </button>
                )}
              </div>

              {/* Filter result summary */}
              {instructorFilter && (
                <div style={{
                  marginBottom: 12, padding: '8px 16px', background: '#eff6ff',
                  borderRadius: 6, border: '1px solid #bfdbfe',
                  fontSize: '0.85rem', color: '#1e40af',
                }}>
                  Showing <strong>{filteredSlots.length}</strong> slot(s) for <strong>"{instructorFilter}"</strong>
                  {filteredSlots.length === 0 && ' — no match found. Try a different name.'}
                </div>
              )}

              {/* Bigger font for calendar events via inline style override */}
              <div style={{ '--event-font-size': '0.8rem', '--event-detail-font-size': '0.72rem' }}>
                <ScheduleCalendar slots={filteredSlots} timeSlots={timeSlots} />
              </div>
            </div>
          </>
        )}
      </main>
    </div>
  );
}