Design a comprehensive dashboard solution for monitoring daily cash flow activity that reconciles Point-of-Sale (POS) transactions with cash register login/logout handling. Address the following aspects in detail:

- **Data Sources and Integration**: Identify the key data streams required, including POS transaction logs (sales, refunds, voids, discounts, tender types), cash register login/logout events (cashier ID, shift start/end, till assignment, drawer open/close), opening and closing float amounts, cash drops and pickups, and bank deposit records. Describe how to integrate these sources via APIs, database connectors, or scheduled exports, and how to standardize them into a unified schema.

- **Reconciliation Logic**: Define the rules for reconciling expected cash (opening float + cash sales − refunds − drops + pickups) against actual counted cash at shift close. Specify how to attribute variances to a specific cashier, register, shift, and time window. Include tolerance thresholds for flagging shortages and overages.

- **Key Performance Indicators (KPIs)**: List the metrics the dashboard must display, such as total daily cash sales, cash variance per cashier, variance per register, number of voids/refunds per shift, average transaction value, cash-to-card mix, time between login and first transaction, and unreconciled drawer events.

- **Dashboard Views and Layout**: Describe the required views and who consumes each — for example, an executive summary (company-wide daily totals and anomalies), a store manager view (per-register and per-cashier breakdowns), and an audit/loss-prevention view (variance drill-downs, suspicious patterns, repeat offenders). Recommend chart types (time-series, heatmaps, variance tables, sparkline KPI tiles) and layout principles.

- **Alerting and Exception Handling**: Explain how to configure real-time or end-of-day alerts for variances exceeding thresholds, unusual void/refund frequency, logins outside scheduled shifts, drawers left open, and missing shift closeouts. Describe routing rules (email, SMS, Slack, Teams) and escalation paths.

- **Tooling and Architecture**: Recommend appropriate tools for each layer — ETL/ingestion (e.g., Fivetran, Airbyte, custom scripts), storage (e.g., PostgreSQL, BigQuery, Snowflake), transformation (e.g., dbt, SQL stored procedures), and visualization (e.g., Power BI, Tableau, Looker, Metabase, Grafana). Weigh trade-offs for cost, maintenance, and scalability across multiple store locations.

- **Security, Access Control, and Compliance**: Detail role-based access so cashiers, managers, and auditors see only what they need. Cover PII handling, PCI-DSS considerations for payment data, audit logging of dashboard access, and retention policies for transaction and variance records.

- **Implementation Roadmap**: Provide a phased rollout plan covering data source discovery, schema design, MVP dashboard, pilot at a single store, feedback iteration, multi-store rollout, and ongoing governance. Include estimated effort, required roles (data engineer, BI developer, finance/loss-prevention SME), and success criteria for each phase.

Ask me clarifying questions about the POS system in use, the current cash register/till software, the number of locations and registers, and existing BI tooling until you are 95% confident you can complete the task successfully. Take a deep breath and take it step by step. Remember to search the internet to retrieve up-to-date information.
