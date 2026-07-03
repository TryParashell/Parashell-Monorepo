import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";

export default function Privacy() {
  return (
    <main className="page-prose py-24">
      <h1 className="font-heading text-2xl text-foreground">
        Parashell Privacy Policy
      </h1>
      <p className="mt-2 text-muted-foreground">Last updated: June 25, 2026</p>

      <div className="mt-12 flex flex-col gap-6 text-muted-foreground">
        <section className="flex flex-col gap-4">
          <h2 className="font-heading text-lg text-foreground">Introduction</h2>
          <p>
            Parashell (“Parashell,” “we,” “us,” or “our”) respects your privacy
            and is committed to protecting personal data. This Privacy Policy
            explains how we collect, use, disclose, store, and otherwise process
            personal data when you access or use Parashell’s software, websites,
            APIs, desktop applications, documentation, hosted services,
            AI-assisted CAD tools, developer tools, integrations, and related
            products and services (collectively, the “Service”).
          </p>
          <p>
            The Service is designed to help users create, modify, automate,
            inspect, and manage CAD models, assemblies, geometry, design files,
            scripts, and related engineering workflows.
          </p>
          <p>
            This Privacy Policy also describes your privacy rights and choices,
            which may vary depending on where you live.
          </p>
          <p>
            Please read this Privacy Policy carefully. By accessing or using the
            Service, you acknowledge that you have been informed about how we
            process personal data as described in this Privacy Policy.
          </p>
          <p>
            This Privacy Policy does not apply where Parashell acts as a data
            processor on behalf of a commercial customer under a separate
            written agreement, such as an enterprise agreement, data processing
            agreement, order form, or similar contract. In those cases, our
            processing of personal data is governed by the applicable customer
            agreement.
          </p>
        </section>

        <section className="flex flex-col gap-4">
          <h2 className="font-heading text-lg text-foreground">
            1. Personal Data We Collect
          </h2>
          <p>We collect personal data in the following categories.</p>

          <h3 className="font-heading text-foreground">
            A. Personal Data You Provide Directly
          </h3>
          <h4 className="font-heading text-foreground">Account Information</h4>
          <p>
            When you create an account or register for the Service, we may
            collect identifiers and contact information such as:
          </p>
          <ul className="flex list-disc flex-col gap-2 pl-6">
            <li>Name</li>
            <li>Email address</li>
            <li>Username</li>
            <li>Password or authentication credentials</li>
            <li>Organization name</li>
            <li>Role or team information</li>
            <li>Account settings and preferences</li>
          </ul>
          <h4 className="font-heading text-foreground">
            Payment and Billing Information
          </h4>
          <p>
            If you purchase paid features, subscriptions, credits, usage-based
            services, or add-ons, we may collect billing-related information
            such as:
          </p>
          <ul className="flex list-disc flex-col gap-2 pl-6">
            <li>Billing name</li>
            <li>Billing address</li>
            <li>Payment method details</li>
            <li>Tax information</li>
            <li>Subscription plan</li>
            <li>Usage records</li>
            <li>Invoice history</li>
            <li>Transaction identifiers</li>
          </ul>
          <p>
            Payment card or bank account information may be processed by our
            third-party payment processor. We may receive limited
            payment-related information from that processor, such as payment
            status, last four digits of a card, card type, billing country, and
            transaction identifiers.
          </p>
          <h4 className="font-heading text-foreground">Inputs and Outputs</h4>
          <p>
            The Service may allow you to submit, upload, import, enter, or
            otherwise provide information and files (“Inputs”), including:
          </p>
          <ul className="flex list-disc flex-col gap-2 pl-6">
            <li>Prompts</li>
            <li>Instructions</li>
            <li>CAD files</li>
            <li>Design files</li>
            <li>Assemblies</li>
            <li>Geometry</li>
            <li>Drawings</li>
            <li>Images</li>
            <li>Scripts</li>
            <li>Code</li>
            <li>Configuration files</li>
            <li>Engineering notes</li>
            <li>Metadata</li>
            <li>Project names</li>
            <li>File names</li>
            <li>Comments</li>
            <li>Feedback on generated results</li>
          </ul>
          <p>
            The Service may generate, return, modify, or suggest outputs based
            on your Inputs (“Outputs”), including:
          </p>
          <ul className="flex list-disc flex-col gap-2 pl-6">
            <li>CAD geometry</li>
            <li>Assemblies</li>
            <li>Design modifications</li>
            <li>Drawings</li>
            <li>Scripts</li>
            <li>Code</li>
            <li>Measurements</li>
            <li>Explanations</li>
            <li>Suggested operations</li>
            <li>File transformations</li>
            <li>Model edits</li>
            <li>Engineering-related suggestions</li>
          </ul>
          <p>
            If your Inputs include personal data, confidential information,
            proprietary information, or third-party content, we may collect and
            process that information as part of providing the Service.
          </p>
          <p>Inputs and Outputs are collectively referred to as “Content.”</p>
          <h4 className="font-heading text-foreground">Communications</h4>
          <p>If you contact us, we may collect:</p>
          <ul className="flex list-disc flex-col gap-2 pl-6">
            <li>Name</li>
            <li>Email address</li>
            <li>Contact details</li>
            <li>Message contents</li>
            <li>Support requests</li>
            <li>Bug reports</li>
            <li>Attachments</li>
            <li>Any other information you choose to provide</li>
          </ul>
          <h4 className="font-heading text-foreground">Feedback</h4>
          <p>
            If you provide feedback, report an issue, rate an Output, submit a
            feature request, or otherwise comment on the Service, we may collect
            the content of your feedback and related context, including the
            relevant interaction, logs, account details, and technical
            information needed to understand or respond to the feedback.
          </p>

          <h3 className="font-heading text-foreground">
            B. Personal Data We Receive From Your Use of the Service
          </h3>
          <h4 className="font-heading text-foreground">
            Device and Browser Information
          </h4>
          <p>
            When you access or use the Service, we may automatically receive
            information about your device, browser, and environment, including:
          </p>
          <ul className="flex list-disc flex-col gap-2 pl-6">
            <li>Device type</li>
            <li>Operating system</li>
            <li>Browser type and version</li>
            <li>Application version</li>
            <li>Installed version of Parashell</li>
            <li>Device identifiers</li>
            <li>Language settings</li>
            <li>Time zone</li>
            <li>Network information</li>
            <li>Internet service provider</li>
            <li>System configuration</li>
            <li>
              Hardware information relevant to performance or compatibility
            </li>
          </ul>
          <h4 className="font-heading text-foreground">Log Information</h4>
          <p>We may collect logs and diagnostic information, including:</p>
          <ul className="flex list-disc flex-col gap-2 pl-6">
            <li>IP address</li>
            <li>Access times</li>
            <li>Authentication events</li>
            <li>Error logs</li>
            <li>Crash logs</li>
            <li>Debug logs</li>
            <li>Request metadata</li>
            <li>API activity</li>
            <li>Security events</li>
            <li>Latency and performance metrics</li>
            <li>Feature usage events</li>
          </ul>
          <h4 className="font-heading text-foreground">Usage Data</h4>
          <p>
            We may collect information about how you use the Service, including:
          </p>
          <ul className="flex list-disc flex-col gap-2 pl-6">
            <li>Features used</li>
            <li>Buttons or menu items selected</li>
            <li>Pages viewed</li>
            <li>Settings changed</li>
            <li>Model or provider selected</li>
            <li>Token usage</li>
            <li>Compute usage</li>
            <li>API calls</li>
            <li>File processing activity</li>
            <li>Subscription or credit usage</li>
            <li>Actions taken in the application</li>
            <li>Interaction patterns with AI-assisted CAD features</li>
          </ul>
          <p>
            Usage Data does not include the contents of your CAD files, prompts,
            generated outputs, or other Content unless specifically stated.
          </p>
          <h4 className="font-heading text-foreground">
            Local Application and Desktop Data
          </h4>
          <p>
            If you use the desktop version of Parashell, the application may
            process data locally on your device, including local files, CAD
            projects, settings, logs, plugins, and application state.
          </p>
          <p>
            Depending on the features you enable, the Service may access or
            process:
          </p>
          <ul className="flex list-disc flex-col gap-2 pl-6">
            <li>Local CAD files selected by you</li>
            <li>Project folders selected by you</li>
            <li>Local application logs</li>
            <li>Crash reports</li>
            <li>Local configuration files</li>
            <li>Plugin-related data</li>
            <li>Locally executed scripts or operations</li>
            <li>File paths and metadata</li>
            <li>
              Local environment information needed for compatibility or
              debugging
            </li>
          </ul>
          <p>
            Parashell does not access arbitrary local files unless required for
            a feature you use, permitted by your operating system, or selected
            or authorized by you.
          </p>
          <h4 className="font-heading text-foreground">
            Cookies and Similar Technologies
          </h4>
          <p>
            We and our service providers may use cookies, pixels, scripts, local
            storage, software development kits, or similar technologies to:
          </p>
          <ul className="flex list-disc flex-col gap-2 pl-6">
            <li>Operate the Service</li>
            <li>Authenticate users</li>
            <li>Maintain sessions</li>
            <li>Remember preferences</li>
            <li>Analyze usage</li>
            <li>Improve performance</li>
            <li>Detect abuse</li>
            <li>Support security features</li>
            <li>Provide relevant communications</li>
          </ul>
          <p>
            You may be able to control cookies through your browser settings.
            Disabling cookies may affect the functionality of the Service.
          </p>
          <h4 className="font-heading text-foreground">Location Information</h4>
          <p>
            We may infer approximate location from technical information such as
            your IP address. We may use this information for:
          </p>
          <ul className="flex list-disc flex-col gap-2 pl-6">
            <li>Security</li>
            <li>Fraud prevention</li>
            <li>Abuse detection</li>
            <li>Tax calculation</li>
            <li>Compliance</li>
            <li>Performance optimization</li>
            <li>Regional availability</li>
            <li>Account protection</li>
          </ul>
          <p>
            We do not collect precise GPS location unless a specific feature
            requires it and you grant permission.
          </p>

          <h3 className="font-heading text-foreground">
            C. Information We Do Not Intentionally Collect
          </h3>
          <p>
            Parashell does not knowingly collect sensitive or special category
            personal data unless you choose to provide it or unless it is
            necessary for a specific feature you use.
          </p>
          <p>
            Sensitive or special category data may include information about:
          </p>
          <ul className="flex list-disc flex-col gap-2 pl-6">
            <li>Health</li>
            <li>Genetics</li>
            <li>Biometrics used for identification</li>
            <li>Religion</li>
            <li>Political opinions</li>
            <li>Race or ethnicity</li>
            <li>Trade union membership</li>
            <li>Sexual orientation</li>
            <li>Criminal convictions</li>
          </ul>
          <p>
            You should not submit sensitive personal data to the Service unless
            you are authorized to do so and the Service expressly supports that
            use.
          </p>
          <p>
            Parashell does not knowingly collect personal data from children
            under 18. If we learn that a person under 18 has provided personal
            data, we may investigate and delete the data or account where
            appropriate.
          </p>
        </section>

        <section className="flex flex-col gap-4">
          <h2 className="font-heading text-lg text-foreground">
            2. How We Use Personal Data
          </h2>
          <p>We may use personal data for the following purposes.</p>
          <h3 className="font-heading text-foreground">
            A. To Provide and Maintain the Service
          </h3>
          <p>We use personal data to:</p>
          <ul className="flex list-disc flex-col gap-2 pl-6">
            <li>Create and manage accounts</li>
            <li>Authenticate users</li>
            <li>Provide access to the Service</li>
            <li>Process Inputs and generate Outputs</li>
            <li>Save settings and preferences</li>
            <li>Enable AI-assisted CAD features</li>
            <li>Enable local and hosted functionality</li>
            <li>Provide APIs and integrations</li>
            <li>Process files and projects</li>
            <li>Support collaboration features</li>
            <li>Deliver requested features</li>
          </ul>
          <h3 className="font-heading text-foreground">
            B. To Process Payments and Manage Billing
          </h3>
          <p>We use personal data to:</p>
          <ul className="flex list-disc flex-col gap-2 pl-6">
            <li>Process payments</li>
            <li>Manage subscriptions</li>
            <li>Calculate usage-based charges</li>
            <li>Issue invoices</li>
            <li>Apply credits</li>
            <li>Detect failed payments</li>
            <li>Prevent billing fraud</li>
            <li>Handle refunds, cancellations, disputes, and chargebacks</li>
            <li>Comply with tax and accounting obligations</li>
          </ul>
          <h3 className="font-heading text-foreground">
            C. To Improve and Develop the Service
          </h3>
          <p>
            We may use personal data, Usage Data, logs, diagnostics, and
            feedback to:
          </p>
          <ul className="flex list-disc flex-col gap-2 pl-6">
            <li>Debug errors</li>
            <li>Repair functionality</li>
            <li>Improve performance</li>
            <li>Improve reliability</li>
            <li>Understand feature usage</li>
            <li>Develop new features</li>
            <li>Improve user experience</li>
            <li>Monitor system health</li>
            <li>Conduct internal research</li>
            <li>Improve safety and abuse detection</li>
          </ul>
          <h3 className="font-heading text-foreground">
            D. To Communicate With You
          </h3>
          <p>We may use personal data to send:</p>
          <ul className="flex list-disc flex-col gap-2 pl-6">
            <li>Account notices</li>
            <li>Billing notices</li>
            <li>Security alerts</li>
            <li>Product updates</li>
            <li>Service announcements</li>
            <li>Support responses</li>
            <li>Legal notices</li>
            <li>Administrative messages</li>
            <li>Marketing communications, where permitted by law</li>
          </ul>
          <p>
            You may opt out of marketing communications, but you may still
            receive important service, legal, billing, and security notices.
          </p>
          <h3 className="font-heading text-foreground">
            E. To Protect the Service and Users
          </h3>
          <p>We may use personal data to:</p>
          <ul className="flex list-disc flex-col gap-2 pl-6">
            <li>Detect fraud</li>
            <li>Prevent abuse</li>
            <li>Investigate security incidents</li>
            <li>Enforce our Terms of Service</li>
            <li>Prevent unauthorized access</li>
            <li>Monitor suspicious activity</li>
            <li>Protect users, Parashell, and third parties</li>
            <li>Prevent misuse of AI, CAD automation, or execution features</li>
          </ul>
          <h3 className="font-heading text-foreground">
            F. To Comply With Law
          </h3>
          <p>We may use personal data to:</p>
          <ul className="flex list-disc flex-col gap-2 pl-6">
            <li>Comply with applicable laws</li>
            <li>Respond to lawful requests</li>
            <li>Meet tax and accounting requirements</li>
            <li>Enforce legal rights</li>
            <li>Resolve disputes</li>
            <li>Maintain required records</li>
            <li>Comply with sanctions, export control, and trade laws</li>
          </ul>
        </section>

        <section className="flex flex-col gap-4">
          <h2 className="font-heading text-lg text-foreground">
            3. AI Model Training and Content Use
          </h2>
          <p>
            Parashell will not use your Content to train AI models, and will not
            permit third parties to use your Content to train AI models, unless
            you have expressly agreed to that use.
          </p>
          <p>
            This means we do not use your prompts, CAD files, design files,
            assemblies, geometry, scripts, code, or generated Outputs for model
            training unless you opt in or otherwise provide explicit permission.
          </p>
          <p>However, we may process Content where necessary to:</p>
          <ol className="flex list-decimal flex-col gap-2 pl-6">
            <li>Provide the Service.</li>
            <li>Generate, modify, or return Outputs.</li>
            <li>Debug or troubleshoot issues you report.</li>
            <li>Investigate abuse, security incidents, or Terms violations.</li>
            <li>Comply with legal obligations.</li>
            <li>Enforce our agreements.</li>
            <li>Protect the safety, security, and integrity of the Service.</li>
          </ol>
          <p>
            If you submit feedback, report an issue, or manually share an
            interaction with us, we may use the information you provide to
            investigate the issue, improve the Service, and improve safety
            systems.
          </p>
          <p>
            We may also use aggregated or de-identified information for
            analytics, research, product improvement, and business purposes.
            Where we de-identify personal data, we will maintain it in
            de-identified form and will not attempt to re-identify it except as
            permitted or required by law.
          </p>
        </section>

        <section className="flex flex-col gap-4">
          <h2 className="font-heading text-lg text-foreground">
            4. How We Share Personal Data
          </h2>
          <p>We may disclose personal data in the following circumstances.</p>
          <h3 className="font-heading text-foreground">
            A. Service Providers and Business Partners
          </h3>
          <p>
            We may share personal data with vendors, contractors, and service
            providers who help us operate, secure, support, and improve the
            Service.
          </p>
          <p>These may include providers of:</p>
          <ul className="flex list-disc flex-col gap-2 pl-6">
            <li>Cloud hosting</li>
            <li>Infrastructure</li>
            <li>AI models</li>
            <li>Payment processing</li>
            <li>Analytics</li>
            <li>Customer support</li>
            <li>Email delivery</li>
            <li>Error monitoring</li>
            <li>Security monitoring</li>
            <li>Logging</li>
            <li>Authentication</li>
            <li>Data storage</li>
            <li>Compliance services</li>
            <li>File processing</li>
            <li>Application distribution</li>
            <li>Usage metering</li>
          </ul>
          <p>
            These parties are authorized to process personal data only as
            necessary to provide services to us and must process personal data
            in accordance with applicable law and contractual obligations.
          </p>
          <h3 className="font-heading text-foreground">
            B. AI Model Providers and Infrastructure Providers
          </h3>
          <p>
            Some features may rely on third-party AI model providers, inference
            providers, cloud providers, or compute providers.
          </p>
          <p>
            When you use features powered by those providers, relevant Inputs,
            Outputs, metadata, and usage information may be transmitted to them
            as necessary to provide the requested functionality.
          </p>
          <p>
            Where the Service allows you to configure your own API keys or
            provider accounts, your use of those providers may be governed by
            their own terms and privacy policies.
          </p>
          <h3 className="font-heading text-foreground">
            C. Third-Party Integrations
          </h3>
          <p>
            The Service may allow you to connect third-party services, plugins,
            extensions, APIs, storage providers, source control systems, model
            providers, CAD-related tools, or other applications.
          </p>
          <p>
            If you choose to connect or use a third-party integration, personal
            data and Content may be shared with that third party as needed to
            provide the integration. The third party’s own terms and privacy
            policy will govern its processing of that data.
          </p>
          <p>
            Parashell is not responsible for the privacy, security, or data
            practices of third-party services that you choose to use.
          </p>
          <h3 className="font-heading text-foreground">
            D. Business Transfers
          </h3>
          <p>
            If Parashell is involved in a merger, acquisition, financing,
            restructuring, bankruptcy, sale of assets, or similar corporate
            transaction, personal data may be disclosed to counterparties,
            advisers, potential acquirers, investors, or other participants in
            the transaction.
          </p>
          <p>
            Personal data may also be transferred as part of such a transaction,
            subject to applicable law.
          </p>
          <h3 className="font-heading text-foreground">
            E. Legal Compliance and Protection
          </h3>
          <p>
            We may disclose personal data to government authorities, courts, law
            enforcement, regulators, or other third parties if we believe
            disclosure is necessary to:
          </p>
          <ol className="flex list-decimal flex-col gap-2 pl-6">
            <li>
              Comply with applicable law, regulation, legal process, or
              governmental request.
            </li>
            <li>
              Protect the rights, safety, privacy, or property of Parashell,
              users, or third parties.
            </li>
            <li>
              Detect, prevent, or investigate fraud, abuse, security incidents,
              or unlawful activity.
            </li>
            <li>Enforce our Terms of Service or other agreements.</li>
            <li>Protect Parashell from legal liability.</li>
            <li>
              Comply with sanctions, export control, or trade restrictions.
            </li>
          </ol>
          <h3 className="font-heading text-foreground">F. Affiliates</h3>
          <p>
            We may share personal data with affiliates, subsidiaries, parent
            companies, or entities under common control with Parashell. They may
            use personal data in a manner consistent with this Privacy Policy.
          </p>
          <h3 className="font-heading text-foreground">
            G. Organization and Business Account Administrators
          </h3>
          <p>
            If you use the Service through an organization, school, company,
            team, or enterprise account, administrators of that account may be
            able to access or manage information associated with your use of the
            Service.
          </p>
          <p>This may include:</p>
          <ul className="flex list-disc flex-col gap-2 pl-6">
            <li>Name</li>
            <li>Email address</li>
            <li>Account status</li>
            <li>Role</li>
            <li>Team membership</li>
            <li>Usage information</li>
            <li>Billing information</li>
            <li>Security settings</li>
            <li>Access controls</li>
            <li>
              Content or activity within organization-controlled workspaces,
              depending on the plan and settings
            </li>
          </ul>
          <p>
            If you create an account using an email address associated with an
            organization, we may disclose limited account-related information to
            that organization where permitted by law.
          </p>
          <h3 className="font-heading text-foreground">
            H. Other Users and Third Parties You Share With
          </h3>
          <p>
            Some features may allow you to share projects, files, Outputs,
            links, workspaces, comments, or other Content with other users or
            third parties.
          </p>
          <p>
            Any information you choose to share may be visible to the people or
            services you share it with and may be processed under their own
            terms and policies.
          </p>
          <h3 className="font-heading text-foreground">I. With Your Consent</h3>
          <p>
            We may disclose personal data when you instruct us to do so or give
            us permission, including through product settings, integrations,
            sharing features, support requests, or explicit consent.
          </p>
        </section>

        <section className="flex flex-col gap-4">
          <h2 className="font-heading text-lg text-foreground">5. Retention</h2>
          <p>
            We retain personal data only for as long as reasonably necessary for
            the purposes described in this Privacy Policy, including:
          </p>
          <ul className="flex list-disc flex-col gap-2 pl-6">
            <li>Providing the Service</li>
            <li>Maintaining your account</li>
            <li>Processing payments</li>
            <li>Meeting legal obligations</li>
            <li>Resolving disputes</li>
            <li>Enforcing agreements</li>
            <li>Maintaining security</li>
            <li>Preventing abuse</li>
            <li>Supporting business operations</li>
            <li>Keeping records required by law</li>
          </ul>
          <p>Retention periods may vary depending on:</p>
          <ul className="flex list-disc flex-col gap-2 pl-6">
            <li>The type of data</li>
            <li>The reason it was collected</li>
            <li>Account settings</li>
            <li>Product settings</li>
            <li>Legal requirements</li>
            <li>Security needs</li>
            <li>
              Whether the data is part of a business or enterprise account
            </li>
            <li>
              Whether the data is needed to resolve disputes or enforce rights
            </li>
          </ul>
          <p>Some local data may remain on your device unless you delete it.</p>
          <p>
            Some temporary interactions, logs, or safety-related records may be
            retained for limited periods even if they do not appear in your
            account history.
          </p>
          <p>
            When personal data is no longer needed, we will delete, erase,
            anonymize, or de-identify it in accordance with applicable law and
            our internal retention practices.
          </p>
        </section>

        <section className="flex flex-col gap-4">
          <h2 className="font-heading text-lg text-foreground">6. Security</h2>
          <p>
            We use commercially reasonable technical, organizational, and
            administrative measures designed to protect personal data against
            unauthorized access, disclosure, alteration, loss, misuse, or
            destruction.
          </p>
          <p>These measures may include:</p>
          <ul className="flex list-disc flex-col gap-2 pl-6">
            <li>Encryption</li>
            <li>Access controls</li>
            <li>Authentication</li>
            <li>Logging and monitoring</li>
            <li>Network security</li>
            <li>Vulnerability management</li>
            <li>Internal access restrictions</li>
            <li>Security review processes</li>
            <li>Vendor review processes</li>
            <li>Incident response procedures</li>
          </ul>
          <p>
            However, no method of transmission over the internet or electronic
            storage is completely secure. We cannot guarantee absolute security.
          </p>
          <p>
            You are responsible for protecting your account credentials,
            devices, local files, backups, API keys, and third-party
            integrations.
          </p>
          <p>
            You should use caution when deciding what Content to submit to the
            Service, especially confidential, proprietary, regulated,
            safety-critical, or sensitive information.
          </p>
        </section>

        <section className="flex flex-col gap-4">
          <h2 className="font-heading text-lg text-foreground">
            7. Your Rights and Choices
          </h2>
          <p>
            Depending on where you live, you may have rights regarding your
            personal data. These may include the right to:
          </p>
          <ul className="flex list-disc flex-col gap-2 pl-6">
            <li>Access personal data we hold about you</li>
            <li>Request correction of inaccurate personal data</li>
            <li>Request deletion of personal data</li>
            <li>Request portability of personal data</li>
            <li>Object to certain processing</li>
            <li>Restrict certain processing</li>
            <li>Withdraw consent where processing is based on consent</li>
            <li>Appeal a denied privacy request</li>
            <li>Lodge a complaint with a data protection authority</li>
          </ul>
          <p>To exercise your rights, contact us at [privacy email].</p>
          <p>
            We may need to verify your identity before processing your request.
            We will not discriminate against you for exercising privacy rights
            available under applicable law.
          </p>
          <p>
            Some rights may be limited by law, security requirements, technical
            limitations, legal obligations, or the rights of others.
          </p>
          <h3 className="font-heading text-foreground">Account Controls</h3>
          <p>
            You may be able to access, update, export, or delete certain account
            information through your account settings.
          </p>
          <h3 className="font-heading text-foreground">Training Preferences</h3>
          <p>
            Where the Service provides settings for model training, feedback
            sharing, telemetry, or product improvement, you may manage those
            preferences through the Service.
          </p>
          <p>
            Unless you expressly agree otherwise, Parashell does not use your
            Content to train AI models.
          </p>
          <h3 className="font-heading text-foreground">
            Marketing Communications
          </h3>
          <p>
            You may opt out of promotional emails by following the unsubscribe
            instructions in those emails.
          </p>
          <p>
            You may still receive non-promotional communications, including
            service, legal, billing, and security notices.
          </p>
          <h3 className="font-heading text-foreground">Cookies</h3>
          <p>
            You may control cookies through your browser settings or through any
            cookie controls we provide. Disabling cookies may affect the
            functionality of the Service.
          </p>
          <h3 className="font-heading text-foreground">
            Automated Decision-Making
          </h3>
          <p>
            Parashell does not make decisions based solely on automated
            processing that produce legal effects or similarly significant
            effects concerning you, unless disclosed separately or permitted by
            law.
          </p>
          <h3 className="font-heading text-foreground">
            Sale, Sharing, and Targeted Advertising
          </h3>
          <p>Parashell does not sell personal data.</p>
          <p>
            Parashell does not share personal data for cross-context behavioral
            advertising or process personal data for targeted advertising as
            those terms are defined under applicable U.S. state privacy laws.
          </p>
          <p>
            Parashell does not process sensitive personal data for the purpose
            of inferring characteristics about a consumer.
          </p>
        </section>

        <section className="flex flex-col gap-4">
          <h2 className="font-heading text-lg text-foreground">
            8. International Data Transfers
          </h2>
          <p>
            Parashell may process personal data in countries other than your
            country of residence, including the United States and other
            jurisdictions where Parashell, its affiliates, or its service
            providers operate.
          </p>
          <p>
            Data protection laws in these countries may differ from those in
            your country.
          </p>
          <p>
            Where required by law, we use legally valid transfer mechanisms to
            protect personal data transferred internationally. These may include
            adequacy decisions, standard contractual clauses, data processing
            agreements, or other lawful mechanisms.
          </p>
          <p>
            For users in the European Economic Area, United Kingdom, or
            Switzerland, personal data may be transferred outside those regions
            only where appropriate safeguards are in place or where another
            lawful transfer mechanism applies.
          </p>
        </section>

        <section className="flex flex-col gap-4">
          <h2 className="font-heading text-lg text-foreground">
            9. Jurisdiction-Specific Disclosures
          </h2>
          <p>
            Some jurisdictions require additional disclosures about how we
            collect and process personal data.
          </p>
          <p>
            The following table summarizes categories of personal data we may
            collect, the purposes for which we use them, and the categories of
            third parties with whom they may be shared.
          </p>
          <Table>
            <TableHeader>
              <TableRow>
                <TableHead>Category of Personal Data</TableHead>
                <TableHead>Examples</TableHead>
                <TableHead>Purposes</TableHead>
                <TableHead>Categories of Recipients</TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              <TableRow>
                <TableCell>Identifiers</TableCell>
                <TableCell>
                  Name, email address, account ID, IP address
                </TableCell>
                <TableCell>
                  Account creation, authentication, security, communication
                </TableCell>
                <TableCell>
                  Service providers, infrastructure providers, affiliates
                </TableCell>
              </TableRow>
              <TableRow>
                <TableCell>Commercial information</TableCell>
                <TableCell>
                  Subscription plan, invoices, payment status, usage charges
                </TableCell>
                <TableCell>
                  Billing, payments, accounting, fraud prevention
                </TableCell>
                <TableCell>
                  Payment processors, accounting providers, service providers
                </TableCell>
              </TableRow>
              <TableRow>
                <TableCell>Internet or network activity</TableCell>
                <TableCell>
                  Log data, access times, browser data, usage events
                </TableCell>
                <TableCell>
                  Security, analytics, debugging, service operation
                </TableCell>
                <TableCell>
                  Analytics providers, infrastructure providers, security
                  providers
                </TableCell>
              </TableRow>
              <TableRow>
                <TableCell>Device information</TableCell>
                <TableCell>
                  Operating system, app version, device type, browser type
                </TableCell>
                <TableCell>
                  Compatibility, diagnostics, performance, security
                </TableCell>
                <TableCell>
                  Infrastructure providers, analytics providers, support
                  providers
                </TableCell>
              </TableRow>
              <TableRow>
                <TableCell>Content</TableCell>
                <TableCell>
                  Prompts, CAD files, geometry, scripts, Outputs, feedback
                </TableCell>
                <TableCell>
                  Providing the Service, support, abuse prevention, legal
                  compliance
                </TableCell>
                <TableCell>
                  Model providers, cloud providers, support providers,
                  integrations, where necessary
                </TableCell>
              </TableRow>
              <TableRow>
                <TableCell>Geolocation information</TableCell>
                <TableCell>Approximate location from IP address</TableCell>
                <TableCell>
                  Security, fraud prevention, compliance, tax, performance
                </TableCell>
                <TableCell>
                  Security providers, infrastructure providers
                </TableCell>
              </TableRow>
              <TableRow>
                <TableCell>Communications</TableCell>
                <TableCell>Support messages, emails, feedback</TableCell>
                <TableCell>
                  Customer support, dispute resolution, product improvement
                </TableCell>
                <TableCell>
                  Support providers, communication providers
                </TableCell>
              </TableRow>
              <TableRow>
                <TableCell>
                  Professional or organizational information
                </TableCell>
                <TableCell>Company, team, role, organization email</TableCell>
                <TableCell>
                  Account administration, enterprise management, access controls
                </TableCell>
                <TableCell>
                  Organization administrators, service providers
                </TableCell>
              </TableRow>
            </TableBody>
          </Table>
          <p>
            We collect and process this information for the business and
            commercial purposes described in this Privacy Policy.
          </p>
          <p>
            We retain each category of personal data for as long as reasonably
            necessary for the purposes described in this Privacy Policy, unless
            a longer retention period is required or permitted by law.
          </p>
        </section>

        <section className="flex flex-col gap-4">
          <h2 className="font-heading text-lg text-foreground">
            10. European Economic Area, United Kingdom, and Swiss Users
          </h2>
          <p>
            If you are located in the European Economic Area, United Kingdom, or
            Switzerland, the following additional information applies.
          </p>
          <h3 className="font-heading text-foreground">Controller</h3>
          <p>
            For personal data processed under this Privacy Policy, the
            controller is:
          </p>
          <p>
            Parashell
            <br />
            Email: privacy@parashell.cloud
          </p>
          <h3 className="font-heading text-foreground">
            Legal Bases for Processing
          </h3>
          <p>We process personal data under the following legal bases:</p>
          <Table>
            <TableHeader>
              <TableRow>
                <TableHead>Purpose</TableHead>
                <TableHead>Legal Basis</TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              <TableRow>
                <TableCell>Providing the Service</TableCell>
                <TableCell>Performance of a contract</TableCell>
              </TableRow>
              <TableRow>
                <TableCell>Creating and managing accounts</TableCell>
                <TableCell>Performance of a contract</TableCell>
              </TableRow>
              <TableRow>
                <TableCell>Processing payments</TableCell>
                <TableCell>
                  Performance of a contract; legal obligation
                </TableCell>
              </TableRow>
              <TableRow>
                <TableCell>Communicating service notices</TableCell>
                <TableCell>
                  Performance of a contract; legitimate interests
                </TableCell>
              </TableRow>
              <TableRow>
                <TableCell>Providing support</TableCell>
                <TableCell>
                  Performance of a contract; legitimate interests
                </TableCell>
              </TableRow>
              <TableRow>
                <TableCell>Improving the Service</TableCell>
                <TableCell>Legitimate interests</TableCell>
              </TableRow>
              <TableRow>
                <TableCell>
                  Security, fraud prevention, and abuse detection
                </TableCell>
                <TableCell>Legitimate interests; legal obligation</TableCell>
              </TableRow>
              <TableRow>
                <TableCell>Legal compliance</TableCell>
                <TableCell>Legal obligation</TableCell>
              </TableRow>
              <TableRow>
                <TableCell>Marketing communications</TableCell>
                <TableCell>
                  Consent or legitimate interests, depending on applicable law
                </TableCell>
              </TableRow>
              <TableRow>
                <TableCell>Optional training or feedback uses</TableCell>
                <TableCell>Consent, where required</TableCell>
              </TableRow>
            </TableBody>
          </Table>
          <p>
            Where we rely on legitimate interests, those interests include
            operating, securing, improving, and developing the Service,
            preventing abuse, supporting users, and protecting our rights and
            the rights of others.
          </p>
          <p>
            Where we rely on consent, you may withdraw consent at any time.
            Withdrawal does not affect processing that occurred before
            withdrawal.
          </p>
          <h3 className="font-heading text-foreground">Your Rights</h3>
          <p>You may have the right to:</p>
          <ul className="flex list-disc flex-col gap-2 pl-6">
            <li>Access your personal data</li>
            <li>Correct inaccurate personal data</li>
            <li>Delete personal data</li>
            <li>Restrict processing</li>
            <li>Object to processing</li>
            <li>Request data portability</li>
            <li>Withdraw consent</li>
            <li>Lodge a complaint with a supervisory authority</li>
          </ul>
          <p>
            If you are in Ireland, your supervisory authority is the Data
            Protection Commission.
          </p>
          <p>
            If you are in another EEA country, you may contact your local data
            protection authority.
          </p>
        </section>

        <section className="flex flex-col gap-4">
          <h2 className="font-heading text-lg text-foreground">
            11. California and U.S. State Privacy Disclosures
          </h2>
          <p>
            If you are a resident of a U.S. state with applicable privacy laws,
            you may have additional rights, including rights to:
          </p>
          <ul className="flex list-disc flex-col gap-2 pl-6">
            <li>Know what personal data we collect</li>
            <li>Access personal data</li>
            <li>Delete personal data</li>
            <li>Correct inaccurate personal data</li>
            <li>Obtain a copy of personal data</li>
            <li>
              Opt out of sale, sharing, or targeted advertising, where
              applicable
            </li>
            <li>Limit use of sensitive personal data, where applicable</li>
            <li>Appeal a denied request</li>
          </ul>
          <p>Parashell does not sell personal data.</p>
          <p>
            Parashell does not share personal data for cross-context behavioral
            advertising.
          </p>
          <p>
            Parashell does not process personal data for targeted advertising as
            defined under applicable U.S. state privacy laws.
          </p>
          <p>
            Parashell does not knowingly collect personal data from children
            under 18.
          </p>
          <p>To exercise applicable rights, contact us at [privacy email].</p>
        </section>

        <section className="flex flex-col gap-4">
          <h2 className="font-heading text-lg text-foreground">
            12. Business and Enterprise Accounts
          </h2>
          <p>
            If you use the Service through a business, school, team, or
            enterprise account, your organization may control certain aspects of
            your use of the Service.
          </p>
          <p>Your organization may be able to:</p>
          <ul className="flex list-disc flex-col gap-2 pl-6">
            <li>Add or remove users</li>
            <li>Manage billing</li>
            <li>View account status</li>
            <li>View usage information</li>
            <li>Configure security settings</li>
            <li>Control access to workspaces or projects</li>
            <li>
              Access organization-controlled Content, depending on plan settings
              and agreements
            </li>
            <li>Enforce organization policies</li>
          </ul>
          <p>
            If your organization provides your account, your use may also be
            subject to that organization’s own policies.
          </p>
        </section>

        <section className="flex flex-col gap-4">
          <h2 className="font-heading text-lg text-foreground">
            13. Third-Party Links
          </h2>
          <p>
            The Service may contain links to third-party websites, applications,
            services, documentation, repositories, model providers, plugins, or
            integrations.
          </p>
          <p>
            This Privacy Policy does not apply to third-party services. We are
            not responsible for their privacy, security, or data practices.
          </p>
          <p>
            You should review the privacy policies and terms of any third-party
            services you choose to use.
          </p>
        </section>

        <section className="flex flex-col gap-4">
          <h2 className="font-heading text-lg text-foreground">
            14. Changes to This Privacy Policy
          </h2>
          <p>We may update this Privacy Policy from time to time.</p>
          <p>
            When we update it, we will post the revised version and update the
            “Last updated” date at the top.
          </p>
          <p>
            If changes are material, we may provide additional notice through
            the Service, email, account settings, website notice, or another
            reasonable method.
          </p>
          <p>
            Your continued use of the Service after the updated Privacy Policy
            becomes effective means you acknowledge the updated policy.
          </p>
        </section>

        <section className="flex flex-col gap-4">
          <h2 className="font-heading text-lg text-foreground">
            15. Contact Us
          </h2>
          <p>
            If you have questions, concerns, or requests regarding this Privacy
            Policy or our processing of personal data, contact us at:
          </p>
          <p>
            Parashell
            <br />
            Email: privacy@parashell.cloud
          </p>
          <p>For support-related requests, contact: contact@parashell.cloud</p>
          <p>For legal notices, contact: contact@parashell.cloud</p>
        </section>
      </div>
    </main>
  );
}
