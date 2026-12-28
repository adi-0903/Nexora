import React, { useState } from 'react';
import {
    Home,
    BookOpen,
    Video,
    Bot,
    FileText,
    CheckSquare,
    TrendingUp,
    ShieldCheck,
    Users,
    Trophy,
    Crown,
    ChevronLeft,
    ChevronRight,
    ArrowRight,
    Lock,
    LogOut,
} from 'lucide-react';
import './Sidebar.css';
import { NexoraWordmark } from './NexoraWordmark';
import { getDefaultPortrait, getPlanName, getPlanTier, hasFeatureAccess } from '../utils/helpers';

export function Sidebar({
    onOpenContact,
    onGoHome,
    onOpenCourses,
    onOpenAssignments,
    onOpenQuizzes,
    onOpenProgress,
    onOpenCommunity,
    onOpenClassroom,
    onOpenDoubts,
    onLogout,
    currentPage,
    userRole,
    userData,
    onOpenBadges,
    onOpenLeaderboard,
    onOpenCatalog,
    onOpenPremium,
    onOpenProfile,
    onOpenNotifications,
}) {
    const isTeacher = userRole === 'teacher';
    const isStudent = userRole === 'student';
    const [isCollapsed, setIsCollapsed] = useState(false);
    const [showTooltip, setShowTooltip] = useState(null);

    const toggleCollapse = () => setIsCollapsed((prev) => !prev);

    const studentSections = [
        {
            label: 'Learning',
            items: [
                { key: 'dashboard', page: 'dashboard', icon: <Home size={18} />, label: 'Dashboard', onClick: onGoHome },
                { key: 'courses', page: 'courses', icon: <BookOpen size={18} />, label: 'My Courses', onClick: onOpenCourses },
                { key: 'classroom', page: 'classroom', feature: 'live_classes_access', icon: <Video size={18} />, label: 'Live Classes', onClick: onOpenClassroom },
                { key: 'doubts', page: 'doubts', feature: 'ai_tutor_access', icon: <Bot size={18} />, label: 'AI Tutor', onClick: onOpenDoubts },
            ],
        },
        {
            label: 'Practice & Growth',
            items: [
                { key: 'assignments', page: 'assignments', feature: 'assignments_access', icon: <FileText size={18} />, label: 'Assignments', onClick: onOpenAssignments || onOpenCourses },
                { key: 'quizzes', page: 'quizzes', feature: 'quizzes_access', icon: <CheckSquare size={18} />, label: 'Quizzes', onClick: onOpenQuizzes || onOpenCourses },
                { key: 'progress', page: 'progress', feature: 'analytics_access', icon: <TrendingUp size={18} />, label: 'Progress', onClick: onOpenProgress || onOpenBadges },
                { key: 'badges', page: 'badges', feature: 'certificate_access', icon: <ShieldCheck size={18} />, label: 'Certificates', onClick: onOpenBadges },
            ],
        },
        {
            label: 'Community',
            items: [
                { key: 'community', page: 'community', feature: 'community_access', icon: <Users size={18} />, label: 'Community', onClick: onOpenCommunity || onOpenNotifications || onOpenContact },
                { key: 'leaderboard', page: 'leaderboard', feature: 'leaderboard_access', icon: <Trophy size={18} />, label: 'Leaderboard', onClick: onOpenLeaderboard },
            ],
        },
    ];

    const defaultSections = [
        {
            label: 'Workspace',
            items: [
                { key: 'dashboard', page: 'dashboard', icon: <Home size={18} />, label: 'Dashboard', onClick: onGoHome },
                { key: 'courses', page: 'courses', icon: <BookOpen size={18} />, label: 'My Courses', onClick: onOpenCourses },
                { key: 'classroom', page: 'classroom', icon: <Video size={18} />, label: 'Live Classes', onClick: onOpenClassroom },
                { key: 'doubts', page: 'doubts', icon: <Bot size={18} />, label: 'AI Tutor', onClick: onOpenDoubts },
            ],
        },
    ];

    const sections = isStudent ? studentSections : defaultSections;

    const tier = getPlanTier(userData);
    const planName = getPlanName(userData);
    const isUltimate = tier === 'ultimate';
    const isPro = tier === 'pro';
    const isStarter = tier === 'starter';
    const avatarSrc =
        userData?.profile_avatar ||
        userData?.profile_image_url ||
        userData?.profile_image ||
        getDefaultPortrait(userData?.name);

    return (
        <aside className={`sidebar ${isCollapsed ? 'collapsed' : ''}`} aria-label="Primary navigation">
            {/* NEXORA Brand Header */}
            <div className="sidebar-header">
                <div
                    className="logo-container"
                    onClick={onGoHome}
                    role="button"
                    tabIndex={0}
                    onKeyDown={(e) => e.key === 'Enter' && onGoHome?.()}
                >
                    <img
                        src="/nexora-emblem.png"
                        alt="NEXORA"
                        className="sidebar-logo-img"
                    />
                    {!isCollapsed && <NexoraWordmark compact />}
                </div>
                <button
                    type="button"
                    className="collapse-toggle"
                    onClick={toggleCollapse}
                    aria-label={isCollapsed ? 'Expand sidebar' : 'Collapse sidebar'}
                    title={isCollapsed ? 'Expand' : 'Collapse'}
                >
                    {isCollapsed ? <ChevronRight size={14} /> : <ChevronLeft size={14} />}
                </button>
            </div>

            {/* Grouped Navigation */}
            <nav className="nav-links">
                {sections.map((section, sIdx) => (
                    <div className="nav-section" key={section.label}>
                        {!isCollapsed && (
                            <span className="nav-section-label">{section.label}</span>
                        )}
                        {isCollapsed && sIdx > 0 && <div className="nav-divider" />}
                        {section.items.map((item) => {
                            const isActive = item.page === currentPage;
                            const isLocked = Boolean(item.feature && isStudent && !hasFeatureAccess(userData, item.feature));
                            return (
                                <button
                                    key={item.key}
                                    type="button"
                                    className={`nav-item ${isActive ? 'active' : ''} ${isLocked ? 'locked' : ''}`}
                                    onClick={() => item.onClick?.()}
                                    onMouseEnter={() => isCollapsed && setShowTooltip(item.key)}
                                    onMouseLeave={() => setShowTooltip(null)}
                                    title={!isCollapsed ? (isLocked ? `${item.label} (Upgrade required)` : item.label) : ''}
                                >
                                    <span className="nav-icon">{item.icon}</span>
                                    {!isCollapsed && <span className="nav-label">{item.label}</span>}
                                    {!isCollapsed && isLocked && (
                                        <span className="nav-lock-pill" title="Upgrade plan to unlock">
                                            <Lock size={12} />
                                        </span>
                                    )}
                                    {isCollapsed && showTooltip === item.key && (
                                        <span className="tooltip">{item.label}</span>
                                    )}
                                </button>
                            );
                        })}
                    </div>
                ))}
            </nav>

            {/* Compact Plan Upgrade Card */}
            {!isCollapsed && isStudent && (
                <div className="sidebar-promo-box">
                    <div className="sidebar-promo-row">
                        <div className="sidebar-promo-crown">
                            <Crown size={15} />
                        </div>
                        <div className="sidebar-promo-text">
                            <h4>
                                {isUltimate
                                    ? 'Ultimate Active'
                                    : isPro
                                      ? 'Go Ultimate'
                                      : isStarter
                                        ? 'Upgrade to Pro'
                                        : 'Upgrade to Pro'}
                            </h4>
                            <p>
                                {isUltimate
                                    ? 'All features unlocked'
                                    : isPro
                                      ? `${planName} • Priority 24/7`
                                      : 'Unlock AI Tutor & Live'}
                            </p>
                        </div>
                    </div>
                    <button
                        type="button"
                        className="sidebar-promo-cta"
                        onClick={() => (onOpenPremium ? onOpenPremium() : (onOpenCatalog ? onOpenCatalog() : onOpenCourses?.()))}
                    >
                        <span>{isUltimate ? 'Manage Plan' : isPro ? 'Go Ultimate' : 'Go Premium'}</span>
                        <ArrowRight size={13} />
                    </button>
                </div>
            )}

            {/* Compact Bottom Profile Footer (moved from Top Header) */}
            {userData && (
                <div className="sidebar-footer">
                    <div
                        className="user-profile"
                        onClick={onOpenProfile}
                        role="button"
                        tabIndex={0}
                        title="Open Settings"
                        onKeyDown={(e) => e.key === 'Enter' && onOpenProfile?.()}
                    >
                        <img
                            src={avatarSrc}
                            alt={userData?.name || 'Profile'}
                            className="user-avatar-img"
                            onError={(e) => { e.currentTarget.src = getDefaultPortrait(userData?.name); }}
                        />
                        {!isCollapsed && (
                            <div className="user-info">
                                <span className="user-name">{userData?.name || 'Learner'}</span>
                                <span className="user-role">{userData?.role || 'Student'}</span>
                            </div>
                        )}
                        {!isCollapsed && onLogout && (
                            <button
                                type="button"
                                className="sidebar-logout-btn"
                                aria-label="Sign out"
                                title="Sign out"
                                onClick={(e) => {
                                    e.stopPropagation();
                                    onLogout();
                                }}
                            >
                                <LogOut size={15} />
                            </button>
                        )}
                    </div>
                </div>
            )}
        </aside>
    );
}
