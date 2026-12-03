const leadForm = document.getElementById('lead-form');
const leadResponse = document.getElementById('lead-response');

if (leadForm) {
    const submitBtn = leadForm.querySelector('button[type="submit"]');
    const phoneInput = document.getElementById('lead-phone');

    if (phoneInput) {
        phoneInput.addEventListener('input', () => {
            const digitsOnly = phoneInput.value.replace(/\D/g, '').slice(0, 10);
            if (phoneInput.value !== digitsOnly) {
                phoneInput.value = digitsOnly;
            }
        });
    }

    leadForm.addEventListener('submit', async (e) => {
        e.preventDefault();

        const rawPhone = phoneInput ? phoneInput.value.trim() : '';
        if (rawPhone && !/^\d{10}$/.test(rawPhone)) {
            leadResponse.style.color = 'var(--danger)';
            leadResponse.textContent = 'Phone number must be exactly 10 digits (no less, no more).';
            phoneInput?.focus();
            return;
        }

        const payload = {
            name: document.getElementById('lead-name').value.trim(),
            email: document.getElementById('lead-email').value.trim(),
            phone: rawPhone || null,
            interest: document.getElementById('lead-interest').value,
            message: document.getElementById('lead-message').value.trim() || null,
        };

        if (submitBtn) submitBtn.disabled = true;
        leadResponse.style.color = 'var(--text-muted)';
        leadResponse.textContent = 'Submitting inquiry...';

        try {
            const response = await fetch('/api/leads', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify(payload),
            });

            let data = {};
            try {
                data = await response.json();
            } catch {
                data = {};
            }

            if (response.ok) {
                leadResponse.style.color = 'var(--success)';
                const emailNote = data.email_pipeline_ready
                    ? 'Confirmation & counselor notification queued.'
                    : 'Lead saved. Admissions will respond within 24 hours.';
                leadResponse.textContent = `Inquiry #${data.lead_id} received. ${emailNote}`;
                leadForm.reset();
            } else {
                leadResponse.style.color = 'var(--danger)';
                if (Array.isArray(data.detail)) {
                    leadResponse.textContent = data.detail.map((err) => err.msg).join(' ');
                } else {
                    leadResponse.textContent = data.detail || 'Submission failed. Please verify your inputs.';
                }
            }
        } catch {
            leadResponse.style.color = 'var(--danger)';
            leadResponse.textContent = 'Network error during lead submission. Please try again.';
        } finally {
            if (submitBtn) submitBtn.disabled = false;
        }
    });
}
