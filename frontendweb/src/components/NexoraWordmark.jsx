import React from 'react';

/**
 * Matches the NEXORA metallic neon-green brand wordmark:
 * sleek italic brushed-silver letterforms with the neon-green
 * glowing slash across "X" and neon triangle inside "A".
 */
export function NexoraWordmark({ compact = false }) {
    return (
        <div
            className={`nx-wordmark-stack ${compact ? 'compact' : ''}`}
            aria-label="NEXORA — Intelligence Beyond Learning"
        >
            <svg
                className="nx-wordmark-svg"
                viewBox="0 0 210 34"
                fill="none"
                xmlns="http://www.w3.org/2000/svg"
                role="img"
                aria-hidden="true"
            >
                <defs>
                    <linearGradient id="nxMetal" x1="0" y1="2" x2="0" y2="30" gradientUnits="userSpaceOnUse">
                        <stop offset="0%" stopColor="#FFFFFF" />
                        <stop offset="48%" stopColor="#D6DCE0" />
                        <stop offset="52%" stopColor="#8F9BA3" />
                        <stop offset="100%" stopColor="#E4E8EC" />
                    </linearGradient>
                    <linearGradient id="nxLimeSlash" x1="0" y1="30" x2="36" y2="2" gradientUnits="userSpaceOnUse">
                        <stop offset="0%" stopColor="#4D9F00" />
                        <stop offset="45%" stopColor="#84CC16" />
                        <stop offset="78%" stopColor="#BEF264" />
                        <stop offset="100%" stopColor="#A3E635" />
                    </linearGradient>
                    <filter id="nxNeonGlow" x="-30%" y="-30%" width="160%" height="160%">
                        <feGaussianBlur stdDeviation="2.2" result="blur" />
                        <feMerge>
                            <feMergeNode in="blur" />
                            <feMergeNode in="SourceGraphic" />
                        </feMerge>
                    </filter>
                </defs>

                {/* N */}
                <path
                    d="M4 28L9.5 6H16.2L24 20.5L27.5 6H33.5L28 28H21.4L13.5 13.4L10 28H4Z"
                    fill="url(#nxMetal)"
                />

                {/* E */}
                <path
                    d="M40 28L45.5 6H69L67.6 11.2H50.3L49.2 14.7H64.5L63.2 19.6H47.9L46.7 22.8H64.8L63.5 28H40Z"
                    fill="url(#nxMetal)"
                />

                {/* X — brushed silver leg + glowing neon-green diagonal slash */}
                <path
                    d="M73.5 6H81.4L97 28H89L73.5 6Z"
                    fill="url(#nxMetal)"
                />
                <path
                    d="M68.5 31L99.5 3H104.5L73.5 31H68.5Z"
                    fill="url(#nxLimeSlash)"
                    filter="url(#nxNeonGlow)"
                />

                {/* O */}
                <path
                    d="M115.5 6H128.5C133.2 6 136 8.8 134.8 13.6L132.7 22C131.5 26 128.4 28 123.5 28H110.5C105.8 28 103 25.2 104.2 20.4L106.3 12C107.5 8 110.6 6 115.5 6ZM114.8 11.2C113.2 11.2 112.2 12 111.7 13.8L110.2 20.2C109.7 22 110.4 22.8 112 22.8H124.2C125.8 22.8 126.8 22 127.3 20.2L128.8 13.8C129.3 12 128.6 11.2 127 11.2H114.8Z"
                    fill="url(#nxMetal)"
                />

                {/* R */}
                <path
                    d="M138.5 28L144 6H162.8C167.2 6 169.5 8.4 168.4 12.8C167.6 16 165.4 18.2 162.1 19.2L166.2 28H159.4L155.8 19.8H146.5L144.4 28H138.5ZM147.8 14.8H158.6C160.5 14.8 161.7 14 162.1 12.5C162.5 11.1 161.6 10.4 159.7 10.4H148.9L147.8 14.8Z"
                    fill="url(#nxMetal)"
                />

                {/* A — arched metallic chevrons + glowing neon triangle */}
                <path
                    d="M170.5 28L187.5 6H194L203.5 28H196.6L190 12.2L177.8 28H170.5Z"
                    fill="url(#nxMetal)"
                />
                <path
                    d="M188.6 19.5L193.6 28H182.2L188.6 19.5Z"
                    fill="#84CC16"
                    filter="url(#nxNeonGlow)"
                />
            </svg>
            <div className="nx-tagline">
                <span>INTELLIGENCE BEYOND </span>
                <span className="nx-tagline-accent">LEARNING.</span>
            </div>
        </div>
    );
}
