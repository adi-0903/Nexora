import React, { useState, useEffect, useCallback, Suspense, lazy } from 'react';
import './App.css';
import { Sidebar } from './components/Sidebar';
import { Header } from './components/Header';
import { LoginPage } from './components/LoginPage';
import { AnnouncementPopup } from './components/AnnouncementPopup';
import { NexoraWordmark } from './components/NexoraWordmark';
import api from './api';

const RESTORABLE_PAGES = new Set([
    'dashboard', 'courses', 'assignments', 'quizzes', 'progress', 'community', 'classroom', 'doubts', 'badges', 'leaderboard', 'premium',
    'notifications', 'contact', 'profile', 'course_catalog',
]);

const NAV_CTX_KEY = 'mentiq_nav_ctx';

function loadNavCtx() {
    if (typeof window === 'undefined') return {};
    try {
        const raw = sessionStorage.getItem(NAV_CTX_KEY);
        return raw ? JSON.parse(raw) : {};
    } catch {
        return {};
    }
}

function clearSessionRouteState() {
    if (typeof window === 'undefined') return;
    try {
        sessionStorage.removeItem(NAV_CTX_KEY);
        Object.keys(sessionStorage)
            .filter((k) => k === 'mentiq_ai_chat' || k.startsWith('mentiq_ai_chat_'))
            .forEach((k) => sessionStorage.removeItem(k));
    } catch {
        // Ignore sessionStorage errors
    }
}

function resolveRestorablePage(hashPage, navCtx = {}) {
    if (hashPage === 'course_detail') return navCtx.selectedCourseId ? 'course_detail' : 'courses';
    if (hashPage === 'lesson_view') {
        return navCtx.selectedLesson ? 'lesson_view' : (navCtx.selectedCourseId ? 'course_detail' : 'courses');
    }
    if (hashPage === 'curriculum_management' || hashPage === 'attendance') {
        return navCtx.selectedCourseId ? hashPage : 'dashboard';
    }
    if (hashPage === 'quiz') {
        return navCtx.selectedQuizId ? 'quiz' : (navCtx.selectedCourseId ? 'course_detail' : 'courses');
    }
    if (hashPage === 'quiz_result') {
        return navCtx.quizResult ? 'quiz_result' : (navCtx.selectedCourseId ? 'course_detail' : 'courses');
    }
    return RESTORABLE_PAGES.has(hashPage) ? hashPage : 'dashboard';
}

function getPageFromHash() {
    if (typeof window === 'undefined') return '';
    return window.location.hash.replace(/^#\/?/, '').trim();
}

// Lazy-loaded role dashboards & feature pages
const StudentDashboard = lazy(() => import('./components/StudentDashboard').then(m => ({ default: m.StudentDashboard })));
const TeacherDashboard = lazy(() => import('./components/TeacherDashboard').then(m => ({ default: m.TeacherDashboard })));
const ProfilePage = lazy(() => import('./components/ProfilePage').then(m => ({ default: m.ProfilePage })));
const NotificationsPage = lazy(() => import('./components/NotificationsPage').then(m => ({ default: m.NotificationsPage })));
const ContactUsPage = lazy(() => import('./components/ContactUsPage').then(m => ({ default: m.ContactUsPage })));
const MyCoursesPage = lazy(() => import('./components/MyCoursesPage').then(m => ({ default: m.MyCoursesPage })));
const AssignmentsPage = lazy(() => import('./components/AssignmentsPage').then(m => ({ default: m.AssignmentsPage })));
const QuizzesPage = lazy(() => import('./components/QuizzesPage').then(m => ({ default: m.QuizzesPage })));
const ProgressPage = lazy(() => import('./components/ProgressPage').then(m => ({ default: m.ProgressPage })));
const CommunityPage = lazy(() => import('./components/CommunityPage').then(m => ({ default: m.CommunityPage })));
const CourseDetailPage = lazy(() => import('./components/CourseDetailPage').then(m => ({ default: m.CourseDetailPage })));
const QuizTakingPage = lazy(() => import('./components/QuizTakingPage').then(m => ({ default: m.QuizTakingPage })));
const QuizResultPage = lazy(() => import('./components/QuizResultPage').then(m => ({ default: m.QuizResultPage })));
const DoubtsPage = lazy(() => import('./components/DoubtsPage').then(m => ({ default: m.DoubtsPage })));
const CurriculumManagementPage = lazy(() => import('./components/CurriculumManagementPage').then(m => ({ default: m.CurriculumManagementPage })));
const AttendanceMarkingPage = lazy(() => import('./components/AttendanceMarkingPage').then(m => ({ default: m.AttendanceMarkingPage })));
const CourseCatalogPage = lazy(() => import('./components/CourseCatalogPage').then(m => ({ default: m.CourseCatalogPage })));
const ClassroomPage = lazy(() => import('./components/ClassroomPage').then(m => ({ default: m.ClassroomPage })));
const LessonViewPage = lazy(() => import('./components/LessonViewPage').then(m => ({ default: m.LessonViewPage })));
const BadgeGallery = lazy(() => import('./components/BadgeGallery'));
const LeaderboardPage = lazy(() => import('./components/LeaderboardPage'));
const PremiumPage = lazy(() => import('./components/PremiumPage'));

class PageErrorBoundary extends React.Component {
    constructor(props) {
        super(props);
        this.state = { hasError: false, refId: '' };
    }

    static getDerivedStateFromError() {
        const refId = `UI-${Math.random().toString(36).slice(2, 10).toUpperCase()}`;
        return { hasError: true, refId };
    }

    componentDidCatch() {
        // Avoid logging component stacks or sensitive props in production browsers
        if (typeof import.meta !== 'undefined' && import.meta.env?.DEV) {
            console.error('View render error', this.state.refId);
        }
    }

    componentDidUpdate(prevProps) {
        if (prevProps.resetKey !== this.props.resetKey && this.state.hasError) {
            this.setState({ hasError: false, refId: '' });
        }
    }

    render() {
        if (this.state.hasError) {
            return (
                <div className="premium-page-wrapper" style={{ textAlign: 'center', padding: '4rem 2rem' }}>
                    <h2 style={{ color: 'white', marginBottom: '0.75rem' }}>Something went wrong loading this view</h2>
                    <p style={{ color: '#94a3b8', marginBottom: '0.75rem' }}>Please return to your dashboard and try again.</p>
                    {this.state.refId && (
                        <p style={{ color: '#64748b', fontSize: '0.8rem', fontFamily: 'monospace', marginBottom: '1.5rem' }}>
                            Reference: {this.state.refId}
                        </p>
                    )}
                    <button
                        className="cyber-submit-btn"
                        onClick={() => {
                            this.setState({ hasError: false, refId: '' });
                            this.props.onRecover?.();
                        }}
                    >
                        RETURN TO DASHBOARD
                    </button>
                </div>
            );
        }
        return this.props.children;
    }
}

const PageLoader = () => (
    <div style={{ display: 'flex', flexDirection: 'column', alignItems: 'center', justifyContent: 'center', minHeight: '60vh', gap: '1rem' }}>
        <div className="splash-loader" style={{ width: '160px' }}>
            <div className="splash-loader-bar"></div>
        </div>
        <span style={{ color: '#94a3b8', fontSize: '0.9rem' }}>Loading workspace...</span>
    </div>
);

function App() {
    const initialCtx = loadNavCtx();
    const [currentPage, setCurrentPage] = useState('login');
    const [userRole, setUserRole] = useState('student');
    const [userData, setUserData] = useState(null);
    const [isInitializing, setIsInitializing] = useState(() =>
        typeof window !== 'undefined' ? Boolean(localStorage.getItem('accessToken')) : false
    );
    const [splashMinDone, setSplashMinDone] = useState(() =>
        typeof import.meta !== 'undefined' && import.meta.env?.MODE === 'test'
    );
    const [splashPhase, setSplashPhase] = useState(0);
    const [splashLeaving, setSplashLeaving] = useState(false);
    const [selectedCourseId, setSelectedCourseId] = useState(initialCtx.selectedCourseId || null);
    const [selectedQuizId, setSelectedQuizId] = useState(initialCtx.selectedQuizId || null);
    const [quizResult, setQuizResult] = useState(initialCtx.quizResult || null);
    const [selectedCourseTitle, setSelectedCourseTitle] = useState(initialCtx.selectedCourseTitle || '');
    const [selectedLesson, setSelectedLesson] = useState(initialCtx.selectedLesson || null);
    const [courseLessons, setCourseLessons] = useState([]);

    useEffect(() => {
        if (typeof window === 'undefined') return;
        try {
            sessionStorage.setItem(
                NAV_CTX_KEY,
                JSON.stringify({
                    selectedCourseId,
                    selectedCourseTitle,
                    selectedQuizId,
                    quizResult,
                    selectedLesson,
                })
            );
        } catch {
            // Ignore sessionStorage errors
        }
    }, [selectedCourseId, selectedCourseTitle, selectedQuizId, quizResult, selectedLesson]);

    const navigateTo = useCallback((page, replace = false) => {
        setCurrentPage(page);
        if (typeof window !== 'undefined' && page !== 'onboarding' && page !== 'login') {
            const targetHash = `#/${page}`;
            if (window.location.hash !== targetHash) {
                if (replace) {
                    window.history.replaceState({ page }, '', targetHash);
                } else {
                    window.history.pushState({ page }, '', targetHash);
                }
            }
        }
    }, []);

    const handleSubscriptionUpdated = useCallback((subscription, entitlements) => {
        setUserData((prev) => {
            if (!prev) return prev;
            return {
                ...prev,
                ...(entitlements ? { entitlements } : {}),
                ...(subscription ? { active_subscription: subscription } : {}),
            };
        });
    }, []);

    useEffect(() => {
        const token = localStorage.getItem('accessToken');

        if (token) {
            api.get('auth/profile/')
                .then(res => {
                    if (res.data && res.data.data) {
                        const user = res.data.data.user || res.data.data;
                        setUserData(user);
                        if (user.role) setUserRole(user.role.toLowerCase());
                        const hashPage = getPageFromHash();
                        const initialPage = resolveRestorablePage(hashPage, loadNavCtx());
                        navigateTo(initialPage, true);
                    } else {
                        localStorage.removeItem('accessToken');
                        localStorage.removeItem('refreshToken');
                        setCurrentPage('login');
                    }
                })
                .catch(() => {
                    localStorage.removeItem('accessToken');
                    localStorage.removeItem('refreshToken');
                    setCurrentPage('login');
                })
                .finally(() => {
                    setIsInitializing(false);
                });
        } else {
            setCurrentPage('login');
            setIsInitializing(false);
        }
    }, [navigateTo]);

    useEffect(() => {
        const handlePopState = () => {
            if (!userData) return;
            const hashPage = getPageFromHash() || 'dashboard';
            if (hashPage === 'course_detail' && !selectedCourseId) {
                setCurrentPage('courses');
            } else if (hashPage === 'lesson_view' && !selectedLesson) {
                setCurrentPage(selectedCourseId ? 'course_detail' : 'courses');
            } else if (hashPage === 'quiz' && !selectedQuizId) {
                setCurrentPage(selectedCourseId ? 'course_detail' : 'courses');
            } else if (hashPage === 'quiz_result' && !quizResult) {
                setCurrentPage(selectedCourseId ? 'course_detail' : 'courses');
            } else if ((hashPage === 'curriculum_management' || hashPage === 'attendance') && !selectedCourseId) {
                setCurrentPage('dashboard');
            } else {
                setCurrentPage(hashPage);
            }
        };

        window.addEventListener('popstate', handlePopState);
        return () => window.removeEventListener('popstate', handlePopState);
    }, [quizResult, selectedCourseId, selectedLesson, selectedQuizId, userData]);

    useEffect(() => {
        const handleSessionExpired = () => {
            setUserData(null);
            setUserRole('student');
            setSelectedCourseId(null);
            setSelectedCourseTitle('');
            setSelectedQuizId(null);
            setQuizResult(null);
            setSelectedLesson(null);
            clearSessionRouteState();
            setCurrentPage('login');
            if (typeof window !== 'undefined' && window.location.hash) {
                window.history.replaceState(null, '', window.location.pathname + window.location.search);
            }
        };

        window.addEventListener('auth:session_expired', handleSessionExpired);
        return () => window.removeEventListener('auth:session_expired', handleSessionExpired);
    }, []);

    useEffect(() => {
        if (typeof import.meta !== 'undefined' && import.meta.env?.MODE === 'test') {
            return undefined;
        }
        const t1 = setTimeout(() => setSplashPhase(1), 950);
        const t2 = setTimeout(() => setSplashPhase(2), 1950);
        const t3 = setTimeout(() => setSplashLeaving(true), 2650);
        const t4 = setTimeout(() => setSplashMinDone(true), 3100);
        return () => {
            clearTimeout(t1);
            clearTimeout(t2);
            clearTimeout(t3);
            clearTimeout(t4);
        };
    }, []);

    if (isInitializing || !splashMinDone) {
        const phaseLabels = [
            'Initializing NEXORA',
            'Syncing your workspace',
            'Launching learning hub',
        ];
        return (
            <div
                className={`splash-screen ${splashLeaving && !isInitializing ? 'is-leaving' : ''}`}
                role="status"
                aria-live="polite"
                aria-label="Preparing your NEXORA workspace"
            >
                <div className="nxs-bg-photo" aria-hidden="true" />
                <div className="nxs-bg-vignette" aria-hidden="true" />
                <div className="nxs-ambient nxs-ambient-lime" aria-hidden="true" />
                <div className="nxs-ambient nxs-ambient-teal" aria-hidden="true" />
                <div className="nxs-sheen" aria-hidden="true" />
                <div className="nxs-particles" aria-hidden="true">
                    <span className="nxs-p p1" />
                    <span className="nxs-p p2" />
                    <span className="nxs-p p3" />
                    <span className="nxs-p p4" />
                    <span className="nxs-p p5" />
                    <span className="nxs-p p6" />
                    <span className="nxs-p p7" />
                    <span className="nxs-p p8" />
                </div>
                <div className="nxs-grid" aria-hidden="true" />

                <div className="nxs-stage">
                    <div className="nxs-lockup">
                        <div className="nxs-emblem-wrap">
                            <img src="/nexora-emblem.png" alt="NEXORA" className="nxs-emblem" />
                        </div>

                        <div className="nxs-wordmark-box">
                            <div className="nxs-wordmark-reveal">
                                <NexoraWordmark />
                            </div>
                            <span className="nxs-tm" aria-hidden="true">TM</span>
                        </div>
                    </div>

                    <div className="nxs-progress-wrap" aria-hidden="true">
                        <div className="nxs-progress-track">
                            <div className="nxs-progress-fill" />
                        </div>
                    </div>

                    <div className="nxs-caption" key={splashPhase}>
                        {phaseLabels[splashPhase] || phaseLabels[0]}
                    </div>
                </div>
            </div>
        );
    }

    const handleLoginSuccess = (userObj) => {
        if (userObj) {
            if (userObj.role) setUserRole(userObj.role.toLowerCase());
            setUserData(userObj);
        }
        navigateTo('dashboard', true);
    };

    const handleLogout = async () => {
        try {
            const refreshToken = localStorage.getItem('refreshToken');
            if (refreshToken) {
                await api.post('auth/logout/', { refresh: refreshToken });
            }
        } catch {
            // Proceed with local logout even if backend call fails
        }
        localStorage.removeItem('accessToken');
        localStorage.removeItem('refreshToken');
        clearSessionRouteState();
        setUserData(null);
        setUserRole('student');
        setSelectedCourseId(null);
        setSelectedCourseTitle('');
        setSelectedQuizId(null);
        setQuizResult(null);
        setSelectedLesson(null);
        setCurrentPage('login');
        if (typeof window !== 'undefined' && window.location.hash) {
            window.history.replaceState(null, '', window.location.pathname + window.location.search);
        }
    };

    if (currentPage === 'login') {
        return <LoginPage onBack={handleLoginSuccess} />;
    }

    const isTeacher = userRole === 'teacher';
    const isStudent = userRole === 'student';
    const shouldHideHeader = currentPage !== 'dashboard';

    const renderPageContent = () => {
        // ══════════ SHARED / ROLE-SPECIFIC PAGES ══════════
        if (currentPage === 'profile') {
            return (
                <ProfilePage
                    userData={userData}
                    onBackToDashboard={() => navigateTo('dashboard')}
                    onLogout={handleLogout}
                    onUpdateProfile={(newProfile) => setUserData(prev => ({ ...prev, ...newProfile }))}
                />
            );
        }
        if (currentPage === 'notifications') {
            return <NotificationsPage userData={userData} onBack={() => navigateTo('dashboard')} />;
        }
        if (currentPage === 'contact') {
            return (
                <ContactUsPage
                    onBack={() => navigateTo('dashboard')}
                    userData={userData}
                    onUpgrade={() => navigateTo('premium')}
                />
            );
        }

        if (currentPage === 'community') {
            return <CommunityPage userData={userData} onUpgrade={() => navigateTo('premium')} />;
        }
            if (currentPage === 'progress') {
                return <ProgressPage userData={userData} onUpgrade={() => navigateTo('premium')} />;
            }
            if (currentPage === 'quizzes') {
                return (
                    <QuizzesPage
                        userData={userData}
                        onUpgrade={() => navigateTo('premium')}
                        onTakeQuiz={(id) => {
                            setSelectedQuizId(id);
                            navigateTo('quiz');
                        }}
                        onBrowseCourses={() => navigateTo('course_catalog')}
                    />
                );
            }
            if (currentPage === 'assignments') {
                return (
                    <AssignmentsPage
                        userData={userData}
                        onUpgrade={() => navigateTo('premium')}
                        onSelectCourse={(id) => {
                            setSelectedCourseId(id);
                            navigateTo('course_detail');
                        }}
                        onBrowseCourses={() => navigateTo('course_catalog')}
                    />
                );
            }
            if (currentPage === 'courses') {
                return (
                    <MyCoursesPage
                        userData={userData}
                        onUpgrade={() => navigateTo('premium')}
                        onBack={() => navigateTo('dashboard')}
                        onSelectCourse={(id) => {
                            setSelectedCourseId(id);
                            navigateTo(isTeacher ? 'curriculum_management' : 'course_detail');
                        }}
                        onBrowseCourses={() => navigateTo('course_catalog')}
                        onOpenRewards={() => navigateTo('badges')}
                        userRole={userRole}
                    />
                );
            }
            if (currentPage === 'classroom') {
                return (
                    <ClassroomPage
                        onBack={() => navigateTo('dashboard')}
                        userRole={userRole}
                        userData={userData}
                        onUpgrade={() => navigateTo('premium')}
                    />
                );
            }
            if (currentPage === 'doubts') {
                return (
                    <DoubtsPage
                        onBack={() => navigateTo('dashboard')}
                        userRole={userRole}
                        userData={userData}
                        onUpgrade={() => navigateTo('premium')}
                    />
                );
            }
            if (currentPage === 'course_detail') {
                return (
                    <CourseDetailPage
                        courseId={selectedCourseId}
                        userData={userData}
                        onUpgrade={() => navigateTo('premium')}
                        onBack={() => navigateTo('dashboard')}
                        onTakeQuiz={(id) => { setSelectedQuizId(id); navigateTo('quiz'); }}
                        onStartLesson={(lesson, allLessons) => {
                            setSelectedLesson(lesson);
                            setCourseLessons(allLessons);
                            navigateTo('lesson_view');
                        }}
                    />
                );
            }
            if (currentPage === 'lesson_view') {
                return (
                    <LessonViewPage
                        lesson={selectedLesson}
                        userRole={userRole}
                        userData={userData}
                        onBack={() => navigateTo('course_detail')}
                        onNext={() => {
                            const idx = courseLessons.findIndex(l => l.id === selectedLesson?.id);
                            if (idx >= 0 && idx < courseLessons.length - 1) setSelectedLesson(courseLessons[idx + 1]);
                        }}
                        onPrev={() => {
                            const idx = courseLessons.findIndex(l => l.id === selectedLesson?.id);
                            if (idx > 0) setSelectedLesson(courseLessons[idx - 1]);
                        }}
                        hasNext={courseLessons.findIndex(l => l.id === selectedLesson?.id) < courseLessons.length - 1}
                        hasPrev={courseLessons.findIndex(l => l.id === selectedLesson?.id) > 0}
                    />
                );
            }
            if (currentPage === 'quiz') {
                return (
                    <QuizTakingPage
                        quizId={selectedQuizId}
                        userRole={userRole}
                        onBack={() => navigateTo('course_detail')}
                        onComplete={(result) => { setQuizResult(result); navigateTo('quiz_result'); }}
                    />
                );
            }
            if (currentPage === 'quiz_result') {
                return (
                    <QuizResultPage
                        result={quizResult}
                        quizId={selectedQuizId}
                        onBack={() => navigateTo('course_detail')}
                        onRetake={() => navigateTo('quiz')}
                    />
                );
            }

        if (isTeacher) {
            if (currentPage === 'curriculum_management') {
                return (
                    <CurriculumManagementPage
                        courseId={selectedCourseId}
                        onBack={() => navigateTo('courses')}
                    />
                );
            }
            if (currentPage === 'attendance') {
                return (
                    <AttendanceMarkingPage
                        courseId={selectedCourseId}
                        courseTitle={selectedCourseTitle}
                        onBack={() => navigateTo('dashboard')}
                    />
                );
            }
        }

        if (isStudent) {
            if (currentPage === 'course_catalog') {
                return (
                    <CourseCatalogPage
                        userData={userData}
                        onUpgrade={() => navigateTo('premium')}
                        onBack={() => navigateTo('dashboard')}
                        onEnrollSuccess={(courseId) => {
                            setSelectedCourseId(courseId);
                            navigateTo('course_detail');
                        }}
                    />
                );
            }
            if (currentPage === 'badges') {
                return (
                    <BadgeGallery
                        userData={userData}
                        onUpgrade={() => navigateTo('premium')}
                        onNavigate={(page) => navigateTo(page)}
                    />
                );
            }
            if (currentPage === 'leaderboard') {
                return <LeaderboardPage userData={userData} onUpgrade={() => navigateTo('premium')} />;
            }
            if (currentPage === 'premium') {
                return (
                    <PremiumPage
                        onContact={() => navigateTo('contact')}
                        onBrowseCourses={() => navigateTo('course_catalog')}
                        onSubscriptionUpdated={handleSubscriptionUpdated}
                    />
                );
            }
        }

        // ══════════ ROLE DASHBOARD FALLBACKS ══════════
        if (isTeacher) {
            return (
                <TeacherDashboard
                    userData={userData}
                    userRole={userRole}
                    onMarkAttendance={(id, title) => {
                        setSelectedCourseId(id);
                        setSelectedCourseTitle(title);
                        navigateTo('attendance');
                    }}
                    onOpenCourses={() => navigateTo('courses')}
                onOpenAssignments={() => navigateTo('assignments')}
                onOpenQuizzes={() => navigateTo('quizzes')}
                onOpenProgress={() => navigateTo('progress')}
                onOpenCommunity={() => navigateTo('community')}
                    onOpenClassroom={() => navigateTo('classroom')}
                    onOpenDoubts={() => navigateTo('doubts')}
                />
            );
        }
        return (
            <StudentDashboard
                userData={userData}
                userRole={userRole}
                onSeeAllCourses={() => navigateTo('courses')}
                onContinueCourse={(id) => { setSelectedCourseId(id); navigateTo('course_detail'); }}
                onEnrollCourse={() => navigateTo('course_catalog')}
                onOpenClassroom={() => navigateTo('classroom')}
                onOpenBadges={() => navigateTo('badges')}
                onUpgrade={() => navigateTo('premium')}
            />
        );
    };

    return (
        <>
            <Sidebar
                onOpenContact={() => navigateTo('contact')}
                onGoHome={() => navigateTo('dashboard')}
                onOpenCourses={() => navigateTo('courses')}
                onOpenAssignments={() => navigateTo('assignments')}
                onOpenQuizzes={() => navigateTo('quizzes')}
                onOpenProgress={() => navigateTo('progress')}
                onOpenCommunity={() => navigateTo('community')}
                onOpenClassroom={() => navigateTo('classroom')}
                onOpenDoubts={() => navigateTo('doubts')}
                onLogout={handleLogout}
                currentPage={currentPage}
                userRole={userRole}
                userData={userData}
                onOpenBadges={() => navigateTo('badges')}
                onOpenLeaderboard={() => navigateTo('leaderboard')}
                onOpenCatalog={() => navigateTo('course_catalog')}
                onOpenPremium={() => navigateTo('premium')}
                onOpenProfile={() => navigateTo('profile')}
                onOpenNotifications={() => navigateTo('notifications')}
            />
            <div className={`main-content ${currentPage === 'classroom' ? 'classroom-mode' : ''} ${currentPage === 'lesson_view' ? 'lesson-view-mode' : ''} ${currentPage === 'doubts' ? 'mentorship-mode' : ''}`}>
                {!shouldHideHeader && (
                    <Header
                        onGetStarted={() => setCurrentPage('login')}
                        userData={userData}
                        isLoggedIn={!!userData}
                        onOpenProfile={() => navigateTo('profile')}
                        onOpenNotifications={() => navigateTo('notifications')}
                        onNavigate={(page) => navigateTo(page)}
                        currentPage={currentPage}
                        userRole={userRole}
                    />
                )}

                <PageErrorBoundary resetKey={currentPage} onRecover={() => navigateTo('dashboard')}>
                    <Suspense fallback={<PageLoader />}>
                        {renderPageContent()}
                    </Suspense>
                </PageErrorBoundary>
            </div>

            {currentPage === 'dashboard' && userData && (
                <AnnouncementPopup userRole={userRole} userData={userData} />
            )}
        </>
    );
}

export default App;
