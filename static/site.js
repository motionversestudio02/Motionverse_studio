const year = document.getElementById("year");
if (year) year.textContent = new Date().getFullYear();

const form = document.getElementById("inquiryForm");
if (form) {
  const message = document.getElementById("formMessage");
  const button = form.querySelector('button[type="submit"]');
  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    message.className = "form-message";
    message.textContent = "Sending your project request…";
    button.disabled = true;
    const original = button.innerHTML;
    button.textContent = "Sending…";
    try {
      const response = await fetch("/api/enquiries", {
        method: "POST",
        headers: {"Content-Type": "application/json", "Accept": "application/json"},
        body: JSON.stringify(Object.fromEntries(new FormData(form).entries()))
      });
      const result = await response.json();
      if (!response.ok) throw new Error(result.error || "We couldn't send your message. Please try again.");
      form.reset();
      message.className = "form-message success";
      message.textContent = "Thanks! Your enquiry has been received. We'll be in touch.";
    } catch (error) {
      message.className = "form-message error";
      message.textContent = error.message || "A connection error occurred. Please try again.";
    } finally {
      button.disabled = false;
      button.innerHTML = original;
    }
  });
}
