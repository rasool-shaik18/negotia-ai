export const scenarios = [
  {
    id: 'vendor', title: 'Vendor Pricing Negotiation', short: 'Negotiate product pricing and terms with a supplier.', category: 'Procurement', icon: 'shopping-cart', duration: '5–10 min', defaultParticipants: 3,
    description: 'A company is negotiating with a supplier to purchase equipment at a fair price while balancing delivery and payment terms.',
    variables: ['Product price', 'Delivery time', 'Payment terms', 'Warranty'],
    agents: [
      { id: 'buyer', name: 'Buyer', role: 'Company buyer', goal: 'Purchase the product at the lowest possible price.', constraints: 'Maximum budget: ₹1,00,000', limit: 100000, personality: 'Collaborative', color: 'blue', initialOffer: 80000 },
      { id: 'vendor', name: 'Vendor', role: 'Supplier', goal: 'Maximise selling price while maintaining profit.', constraints: 'Minimum price: ₹85,000', limit: 85000, personality: 'Aggressive', color: 'rose', initialOffer: 110000 },
      { id: 'manager', name: 'Procurement Head', role: 'Internal approver', goal: 'Ensure a cost-effective and feasible deal.', constraints: 'Approved budget: ₹1,05,000', limit: 105000, personality: 'Risk-averse', color: 'violet', initialOffer: 95000 }
    ]
  },
  {
    id: 'job', title: 'Job Offer Negotiation', short: 'Discuss salary, benefits and employment terms.', category: 'Career', icon: 'briefcase-business', duration: '5–10 min', defaultParticipants: 3,
    description: 'A candidate negotiates an employment package with company representatives, balancing compensation and workplace benefits.',
    variables: ['Annual salary', 'Joining bonus', 'Work arrangement', 'Joining date'],
    agents: [
      { id: 'candidate', name: 'Candidate', role: 'Job applicant', goal: 'Secure a competitive compensation package.', constraints: 'Minimum expected salary: ₹8 LPA', limit: 8, personality: 'Collaborative', color: 'blue', initialOffer: 11 },
      { id: 'hr', name: 'HR Manager', role: 'Recruiter', goal: 'Hire within the approved compensation range.', constraints: 'Maximum salary: ₹10 LPA', limit: 10, personality: 'Risk-averse', color: 'rose', initialOffer: 9 },
      { id: 'hiring', name: 'Hiring Manager', role: 'Department representative', goal: 'Secure a suitable candidate for the team.', constraints: 'Approved budget: ₹10 LPA', limit: 10, personality: 'Collaborative', color: 'violet', initialOffer: 9.5 }
    ]
  },
  {
    id: 'budget', title: 'Project Budget Allocation', short: 'Allocate a limited budget across project teams.', category: 'Planning', icon: 'chart-no-axes-combined', duration: '10–15 min', defaultParticipants: 3,
    description: 'Department representatives negotiate how to distribute a limited project budget while protecting essential requirements.',
    variables: ['Marketing allocation', 'Technology allocation', 'Operations', 'Project priorities'],
    agents: [
      { id: 'marketing', name: 'Marketing Manager', role: 'Marketing department', goal: 'Secure sufficient funding for campaigns.', constraints: 'Target ₹4 lakh; minimum ₹3 lakh', limit: 3, personality: 'Aggressive', color: 'blue', initialOffer: 4 },
      { id: 'technology', name: 'Technology Manager', role: 'Technology department', goal: 'Secure sufficient funding for development.', constraints: 'Target ₹5 lakh; minimum ₹4 lakh', limit: 4, personality: 'Collaborative', color: 'rose', initialOffer: 5 },
      { id: 'finance', name: 'Finance Manager', role: 'Finance department', goal: 'Keep total spending within the approved budget.', constraints: 'Total available budget: ₹8 lakh', limit: 8, personality: 'Risk-averse', color: 'violet', initialOffer: 8 }
    ]
  }
];

export const personalityOptions = [
  { value: 'Aggressive', description: 'Firm positions and limited concessions', icon: 'flame' },
  { value: 'Collaborative', description: 'Flexible and focused on mutual value', icon: 'handshake' },
  { value: 'Risk-averse', description: 'Cautious and careful before accepting', icon: 'shield-check' }
];
