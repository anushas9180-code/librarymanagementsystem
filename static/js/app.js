document.addEventListener("DOMContentLoaded", () => {
  const toggle = document.getElementById("menuToggle");
  const sidebar = document.getElementById("sidebar");
  if (toggle && sidebar) {
    toggle.addEventListener("click", () => sidebar.classList.toggle("sidebar-open"));
    document.addEventListener("click", (event) => {
      if (window.innerWidth <= 760 && sidebar.classList.contains("sidebar-open")
          && !sidebar.contains(event.target) && !toggle.contains(event.target)) {
        sidebar.classList.remove("sidebar-open");
      }
    });
  }

  document.querySelectorAll("form[data-confirm]").forEach((form) => {
    form.addEventListener("submit", (event) => {
      if (!window.confirm(form.dataset.confirm)) event.preventDefault();
    });
  });

  document.querySelectorAll("[data-password-toggle]").forEach((button) => {
    button.addEventListener("click", () => {
      const input = button.parentElement.querySelector("input");
      const show = input.type === "password";
      input.type = show ? "text" : "password";
      button.setAttribute("aria-label", show ? "Hide password" : "Show password");
      button.innerHTML = `<i class="bi bi-eye${show ? "-slash" : ""}"></i>`;
    });
  });

  document.querySelectorAll('input[type="date"]').forEach((input) => {
    input.addEventListener("change", () => {
      if (input.name === "issue_date") {
        const dueDate = document.querySelector('input[name="due_date"]');
        if (dueDate) dueDate.min = input.value;
      }
    });
  });
});
