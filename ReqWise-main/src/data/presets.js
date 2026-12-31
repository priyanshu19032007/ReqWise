export const DEMO_PRESETS = [
  {
    id: 'restaurant',
    label: 'Messy WhatsApp (Restaurant)',
    text: `Hey bro, we need a modern website for our restaurant SpiceRoute ASAP. Customers should be able to see our online menu, book table reservations, and pay via UPI payment. Budget is around ₹35,000 and we want to launch before next month's festival. Also add a simple admin panel so my manager can manage orders, cancellations, and refunds easily.`,
  },
  {
    id: 'vague',
    label: 'Ultra-Vague Client Email',
    text: `Hi team, please build a clean, modern website for my fitness brand quickly. It should look premium, be mobile friendly, and help us get more leads. Let's keep it simple and affordable. Can you start this week?`,
  },
  {
    id: 'agency',
    label: 'Detailed SaaS Request',
    text: `We need a 5-page marketing website (Home, Features, Pricing, About, Contact) for our B2B analytics tool by May 15. We will provide all copy and brand assets in Figma by May 1. Must include a working contact form connected to email and a pricing toggle (monthly/yearly). Budget is capped at $2,500. Hosting setup and SEO details are still undecided.`,
  },
];

export const MOCK_ANALYSIS = {
  readiness_score: 48,
  confirmed: [
    {
      id: 'c1',
      category: 'Purpose',
      point: 'Website for restaurant "SpiceRoute"',
      exact_quote: 'website for our restaurant SpiceRoute',
    },
    {
      id: 'c2',
      category: 'Feature',
      point: 'Online menu display for customers',
      exact_quote: 'see our online menu',
    },
    {
      id: 'c3',
      category: 'Feature',
      point: 'Table reservation booking functionality',
      exact_quote: 'book table reservations',
    },
    {
      id: 'c4',
      category: 'Feature',
      point: 'UPI payment integration',
      exact_quote: 'pay via UPI payment',
    },
    {
      id: 'c5',
      category: 'Constraint',
      point: 'Approximate budget of ₹35,000',
      exact_quote: 'Budget is around ₹35,000',
    },
  ],
  unclear: [
    {
      id: 'u1',
      term: 'modern / ASAP',
      exact_quote: 'modern website for our restaurant SpiceRoute ASAP',
      risk: '"Modern" is subjective and "ASAP" is not a concrete deadline—high risk of scope and timeline mismatch.',
    },
    {
      id: 'u2',
      term: 'simple admin panel',
      exact_quote: 'simple admin panel so my manager can manage orders',
      risk: 'Unclear if this requires role-based logins, inventory editing, or real-time kitchen alerts.',
    },
    {
      id: 'u3',
      term: 'cancellations & refunds',
      exact_quote: 'cancellations, and refunds easily',
      risk: 'Refund rules, time windows, and automated vs. manual UPI refund flows are not defined.',
    },
    {
      id: 'u4',
      term: "next month's festival",
      exact_quote: "launch before next month's festival",
      risk: 'Exact calendar launch date is not stated.',
    },
  ],
  missing: [
    {
      id: 'm1',
      area: 'Pages / Screen Scope',
      impact: 'Exact number of pages (e.g., Home, Menu, About, Contact, Checkout) is not specified.',
    },
    {
      id: 'm2',
      area: 'Content & Brand Asset Owner',
      impact: 'Unconfirmed who will provide food photography, menu text, and restaurant logo.',
    },
    {
      id: 'm3',
      area: 'Definition of Done & Deployment',
      impact: 'No mention of domain, hosting ownership, or final acceptance testing criteria.',
    },
  ],
  draft_brief: {
    project_goal: 'Build a restaurant website for SpiceRoute with online menu, table booking, and UPI payments.',
    pages_and_scope: 'To be confirmed',
    key_features: 'Online Menu, Table Reservations, UPI Payment, Manager Admin Panel (details TBC)',
    content_and_assets: 'To be confirmed',
    timeline_and_deadline: 'To be confirmed',
    budget_and_constraints: 'Around ₹35,000',
    definition_of_done: 'To be confirmed',
  },
  deliverables_checklist: [
    { id: 'd1', item: 'Online Menu View', source_quote: 'see our online menu', checked: false },
    { id: 'd2', item: 'Table Reservation System', source_quote: 'book table reservations', checked: false },
    { id: 'd3', item: 'UPI Payment Checkout', source_quote: 'pay via UPI payment', checked: false },
    { id: 'd4', item: 'Manager Admin Panel (Scope TBC)', source_quote: 'simple admin panel', checked: false },
  ],
  dependencies: [
    { blocker: 'Missing: Pages / Screen Scope', blocks: 'Confirmed: Online Menu & Site Layout', type: 'missing' },
    { blocker: 'Missing: Content & Brand Assets', blocks: 'Confirmed: Online Menu View', type: 'missing' },
    { blocker: 'Unclear: Refund & Cancellation Rules', blocks: 'Confirmed: UPI Payment Checkout', type: 'unclear' },
    { blocker: 'Unclear: Admin Panel Permissions', blocks: 'Confirmed: Manager Admin Panel', type: 'unclear' },
    { blocker: 'Missing: Hosting & Definition of Done', blocks: 'Unclear: Festival Launch Deadline', type: 'missing' },
  ],
  client_questions: [
    {
      id: 'q1',
      priority: 'Blocker',
      field: 'timeline_and_deadline',
      question: 'What is the exact calendar date you need the website live before the festival?',
    },
    {
      id: 'q2',
      priority: 'Blocker',
      field: 'pages_and_scope',
      question: 'Which exact pages do you need (e.g., Home, Menu, Reservations, Contact)?',
    },
    {
      id: 'q3',
      priority: 'Blocker',
      field: 'content_and_assets',
      question: 'Will you provide the food photos, menu items/prices, and logo, or should we source them?',
    },
    {
      id: 'q4',
      priority: 'Clarification',
      field: 'definition_of_done',
      question: 'Do you already have a domain and hosting provider, and what are your refund/cancellation rules for UPI orders?',
    },
  ],
};