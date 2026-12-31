import React from 'react';

export default function ReqWiseLogo({ className = '' }) {
  return (
    <div
      className={`rw-stage inline-flex select-none items-center justify-center ${className}`}
      aria-label="ReqWise"
    >
      <svg
        viewBox="20 4 294 90"
        className="h-16 w-auto sm:h-[74px]"
        role="img"
        aria-labelledby="reqwise-logo-title"
      >
        <title id="reqwise-logo-title">ReqWise</title>

        {/* Concentric ripple circles centered at (226, 13) */}
        <circle
          className="rw-ripple rw-ripple-1"
          cx="226"
          cy="13"
          r="10"
          fill="none"
          stroke="var(--tick)"
          strokeWidth="2"
        />
        <circle
          className="rw-ripple rw-ripple-2"
          cx="226"
          cy="13"
          r="10"
          fill="none"
          stroke="var(--tick)"
          strokeWidth="1.5"
        />

        {/* Wordmark "Req" */}
        <text className="rw-letter rw-l1" x="26" y="75">
          R
        </text>
        <text className="rw-letter rw-l2" x="66" y="75">
          e
        </text>
        <text className="rw-letter rw-l3" x="102" y="75">
          q
        </text>

        {/* Left half of W */}
        <polygon
          className="rw-w-left"
          points="142,27 156,27 167,60 178,27 192,27 174,75 160,75"
        />

        {/* Emerald-green tick right half of W */}
        <polygon
          className="rw-w-tick"
          points="178,27 192,27 201,59 218,13 233,13 208,75 194,75"
        />

        {/* 4-point spark glint at (226, 13) */}
        <path
          className="rw-spark"
          d="M 226 3 L 228.4 10.6 L 236 13 L 228.4 15.4 L 226 23 L 223.6 15.4 L 216 13 L 223.6 10.6 Z"
        />

        {/* Wordmark "ise" */}
        <text className="rw-letter rw-l4" x="225" y="75">
          i
        </text>
        <text className="rw-letter rw-l5" x="242" y="75">
          s
        </text>
        <text className="rw-letter rw-l6" x="275" y="75">
          e
        </text>
      </svg>
    </div>
  );
}
