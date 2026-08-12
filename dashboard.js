/**
 * TruthMachine Web Dashboard Logic
 */

document.addEventListener('DOMContentLoaded', () => {
    // Application State
    const state = {
        activeTab: 'entities',
        datasets: {
            entities: [],
            public_employees: [],
            campaign_finance: [],
            nonprofit_orgs: [],
            federal_spending: []
        },
        filteredData: []
    };

    // DOM References
    const navButtons = document.querySelectorAll('.nav-btn');
    const tableTitle = document.getElementById('table-title');
    const tableHeaders = document.getElementById('table-headers');
    const tableBody = document.getElementById('table-body');
    const tableFilterInput = document.getElementById('table-filter');
    
    const searchForm = document.getElementById('search-form');
    const searchQuery = document.getElementById('search-query');
    const searchSource = document.getElementById('search-source');
    const searchLimit = document.getElementById('search-limit');
    
    const openIngestBtn = document.getElementById('open-ingest-btn');
    const ingestModal = document.getElementById('ingest-modal');
    const closeModalBtn = document.getElementById('close-modal-btn');
    
    const ingestForm = document.getElementById('ingest-form');
    const ingestQuery = document.getElementById('ingest-query');
    const ingestSource = document.getElementById('ingest-source');
    const ingestLimit = document.getElementById('ingest-limit');
    
    const terminalArea = document.getElementById('terminal-area');
    const terminalBody = document.getElementById('terminal-body');

    // Metrics DOM references
    const statSalaries = document.getElementById('stat-salaries-count');
    const statDonations = document.getElementById('stat-donations-count');
    const statNonprofits = document.getElementById('stat-nonprofits-count');
    const statSpending = document.getElementById('stat-spending-count');

    // Headers Configuration for Datasets
    const tableConfigs = {
        entities: {
            title: 'Entity Cross-Reference Index',
            headers: ['Canonical Name', 'Entity Type', 'Source Link', 'Linked ID', 'Record Details'],
            fields: ['canonical_name', 'entity_type', 'linked_source', 'linked_id', 'details']
        },
        salaries: {
            title: 'Public Employee Salary Register',
            headers: ['Employee Name', 'Agency', 'Job Title', 'Pay Plan / Grade', 'Salary', 'Year', 'Location'],
            fields: ['name', 'agency', 'job_title', 'grade', 'salary', 'fiscal_year', 'location']
        },
        donations: {
            title: 'Campaign Finance & Contributions',
            headers: ['Contributor Name', 'Recipient', 'Employer / Occupation', 'Transaction Amount', 'Transaction Date', 'Election Cycle'],
            fields: ['contributor_name', 'recipient_name', 'contributor_employer', 'amount', 'transaction_date', 'election_cycle']
        },
        nonprofits: {
            title: 'Non-Profit Organization Registry (IRS 990)',
            headers: ['Organization Name', 'EIN', 'City / State', 'Tax Status', 'Total Revenue', 'Tax Year'],
            fields: ['org_name', 'ein', 'state', 'tax_status', 'total_revenue', 'tax_year']
        },
        spending: {
            title: 'Federal Contracts & Spending Awards',
            headers: ['Award ID', 'Recipient', 'Awarding Agency', 'Award Amount', 'Award Type', 'Contract Description'],
            fields: ['award_id', 'recipient_name', 'awarding_agency', 'award_amount', 'award_type', 'description']
        }
    };

    // 1. Navigation Logic
    navButtons.forEach(btn => {
        btn.addEventListener('click', (e) => {
            navButtons.forEach(b => b.classList.remove('active'));
            btn.classList.add('active');
            
            const tabId = btn.getAttribute('data-tab');
            switchTab(tabId);
        });
    });

    function switchTab(tabId) {
        // Map UI navigation tab to state data tab
        const mapping = {
            'dashboard': 'entities',
            'entities': 'entities',
            'salaries': 'salaries',
            'donations': 'donations',
            'nonprofits': 'nonprofits',
            'spending': 'spending'
        };
        
        state.activeTab = mapping[tabId] || 'entities';
        renderTable();
    }

    // 2. Formatting Helpers
    function formatValue(field, value) {
        if (value === null || value === undefined) return '—';
        if (field === 'salary' || field === 'amount' || field === 'total_revenue' || field === 'award_amount') {
            return new Intl.NumberFormat('en-US', { style: 'currency', currency: 'USD' }).format(value);
        }
        return value;
    }

    // 3. Render Data Table
    function renderTable() {
        const config = tableConfigs[state.activeTab];
        if (!config) return;

        // Set Title
        tableTitle.textContent = config.title;

        // Set Headers
        tableHeaders.innerHTML = '';
        config.headers.forEach(h => {
            const th = document.createElement('th');
            th.textContent = h;
            tableHeaders.appendChild(th);
        });

        // Set Body
        tableBody.innerHTML = '';
        
        // Retrieve matching data list
        const keyMap = {
            entities: 'entities',
            salaries: 'public_employees',
            donations: 'campaign_finance',
            nonprofits: 'nonprofit_orgs',
            spending: 'federal_spending'
        };
        const stateKey = keyMap[state.activeTab];
        let items = state.datasets[stateKey] || [];
        
        // Apply local view filtering
        const filterVal = tableFilterInput.value.toLowerCase().trim();
        if (filterVal) {
            items = items.filter(item => {
                return Object.values(item).some(val => 
                    String(val).toLowerCase().includes(filterVal)
                );
            });
        }

        if (items.length === 0) {
            tableBody.innerHTML = `
                <tr>
                    <td colspan="${config.headers.length}" class="placeholder-row">
                        <div class="placeholder-content">
                            <span class="placeholder-icon">📁</span>
                            <p>No records found. Ingest or search to load database information.</p>
                        </div>
                    </td>
                </tr>
            `;
            return;
        }

        // Render rows
        items.forEach(item => {
            const tr = document.createElement('tr');
            config.fields.forEach(field => {
                const td = document.createElement('td');
                td.textContent = formatValue(field, item[field]);
                tr.appendChild(td);
            });
            tableBody.appendChild(tr);
        });
    }

    // 4. Update Stats Metrics Panel
    function updateMetrics() {
        statSalaries.textContent = state.datasets.public_employees.length;
        statDonations.textContent = state.datasets.campaign_finance.length;
        statNonprofits.textContent = state.datasets.nonprofit_orgs.length;
        statSpending.textContent = state.datasets.federal_spending.length;
    }

    // 5. Query execution logic (AJAX Request)
    searchForm.addEventListener('submit', async (e) => {
        e.preventDefault();
        
        const payload = {
            query: searchQuery.value,
            source: searchSource.value,
            limit: parseInt(searchLimit.value)
        };

        const submitBtn = searchForm.querySelector('.submit-btn');
        const origBtnText = submitBtn.innerHTML;
        submitBtn.innerHTML = '<span>Searching...</span>';
        submitBtn.disabled = true;

        try {
            const res = await fetch('/api/query', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify(payload)
            });

            if (!res.ok) throw new Error(`Query failed with status ${res.status}`);
            
            const data = await res.json();
            
            // Populate State
            state.datasets.entities = data.entity_index || [];
            state.datasets.public_employees = data.records.public_employees || [];
            state.datasets.campaign_finance = data.records.campaign_finance || [];
            state.datasets.nonprofit_orgs = data.records.nonprofit_orgs || [];
            state.datasets.federal_spending = data.records.federal_spending || [];

            updateMetrics();
            renderTable();

        } catch (err) {
            alert(`Research Error: ${err.message}`);
        } finally {
            submitBtn.innerHTML = origBtnText;
            submitBtn.disabled = false;
        }
    });

    // 6. Ingestion real-time console log reader (Server Sent Events / Fetch streaming)
    ingestForm.addEventListener('submit', async (e) => {
        e.preventDefault();
        
        const payload = {
            query: ingestQuery.value,
            source: ingestSource.value,
            limit: parseInt(ingestLimit.value)
        };

        // UI updates
        terminalArea.classList.remove('hidden');
        terminalBody.textContent = 'Initializing crawlers and OCR pipeline engine...\n';
        
        const submitBtn = ingestForm.querySelector('.submit-btn');
        submitBtn.disabled = true;
        submitBtn.textContent = 'Ingesting...';

        try {
            const response = await fetch('/api/ingest', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify(payload)
            });

            if (!response.ok) throw new Error(`Server responded with ${response.status}`);

            const reader = response.body.getReader();
            const decoder = new TextDecoder('utf-8');
            let buffer = '';

            while (true) {
                const { done, value } = await reader.read();
                if (done) break;

                buffer += decoder.decode(value, { stream: true });
                
                // Parse lines matching Server-Sent Events pattern
                let lines = buffer.split('\n');
                buffer = lines.pop(); // Keep partial line in buffer

                for (let line of lines) {
                    if (line.startsWith('data: ')) {
                        let logText = line.substring(6).trim();
                        if (logText) {
                            terminalBody.textContent += logText + '\n';
                            terminalBody.scrollTop = terminalBody.scrollHeight;
                        }
                    }
                }
            }

        } catch (err) {
            terminalBody.textContent += `[CRITICAL ERROR] Ingestion failed: ${err.message}\n`;
        } finally {
            submitBtn.disabled = false;
            submitBtn.textContent = 'Initialize Crawler & Run OCR';
        }
    });

    // 7. Modal Listeners
    openIngestBtn.addEventListener('click', () => {
        ingestModal.classList.remove('hidden');
    });

    closeModalBtn.addEventListener('click', () => {
        ingestModal.classList.add('hidden');
        terminalArea.classList.add('hidden');
        terminalBody.textContent = '';
    });

    tableFilterInput.addEventListener('input', () => {
        renderTable();
    });
});
