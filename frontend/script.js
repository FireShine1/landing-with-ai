const form = document.getElementById("contact-form");
const statusEl = document.getElementById("form-status");
const submitBtn = document.getElementById("submit-btn");
const submitSpinner = document.getElementById("submit-spinner");
const submitBtnText = document.getElementById("submit-btn-text");

const API_URL = "/api/contact";

form.addEventListener("submit", async (event) => {
  event.preventDefault();
  statusEl.textContent = "";
  statusEl.className = "form-status";

  const payload = {
    name: document.getElementById("name").value.trim(),
    phone: document.getElementById("phone").value.trim(),
    email: document.getElementById("email").value.trim(),
    comment: document.getElementById("comment").value.trim(),
  };

  submitBtn.disabled = true;
  submitSpinner.hidden = false;
  submitBtnText.textContent = "Отправка...";

  try {
    const response = await fetch(API_URL, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });

    const data = await response.json();

    if (response.ok) {
      statusEl.textContent = "Спасибо! Сообщение отправлено, проверьте почту.";
      statusEl.classList.add("success");
      form.reset();
    } else if (response.status === 422) {
      const firstError = data.errors?.[0]?.msg || "Проверьте правильность заполнения полей.";
      statusEl.textContent = firstError;
      statusEl.classList.add("error");
    } else if (response.status === 429) {
      statusEl.textContent = "Слишком много попыток. Пожалуйста, попробуйте позже.";
      statusEl.classList.add("error");
    } else {
      statusEl.textContent = data.detail || "Произошла ошибка. Попробуйте позже.";
      statusEl.classList.add("error");
    }
  } catch (err) {
    statusEl.textContent = "Не удалось связаться с сервером. Проверьте соединение.";
    statusEl.classList.add("error");
  } finally {
    submitBtn.disabled = false;
    submitSpinner.hidden = true;
    submitBtnText.textContent = "Отправить";
  }
});
