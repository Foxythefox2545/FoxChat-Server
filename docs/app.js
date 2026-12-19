(() => {
  const authView = document.getElementById("authView");
  const chatView = document.getElementById("chatView");
  const loginTab = document.getElementById("loginTab");
  const signupTab = document.getElementById("signupTab");
  const title = document.getElementById("formTitle");
  const subtitle = document.getElementById("formSubtitle");
  const note = document.getElementById("formNote");
  const submitText = document.getElementById("submitText");
  const password = document.getElementById("password");
  const notice = document.getElementById("authNotice");
  let mode = "login";

  function setMode(nextMode) {
    mode = nextMode;
    const signup = mode === "signup";
    loginTab.classList.toggle("active", !signup);
    signupTab.classList.toggle("active", signup);
    loginTab.setAttribute("aria-selected", String(!signup));
    signupTab.setAttribute("aria-selected", String(signup));
    title.textContent = signup ? "Create your FoxID" : "Welcome back";
    subtitle.textContent = signup ? "One account to start your FoxChat journey." : "Sign in to continue to FoxChat.";
    note.textContent = signup ? "Choose a username and a strong password." : "Use your FoxID to sign in.";
    submitText.textContent = signup ? "Create preview account" : "Continue";
    password.autocomplete = signup ? "new-password" : "current-password";
    notice.hidden = true;
  }

  loginTab.addEventListener("click", () => setMode("login"));
  signupTab.addEventListener("click", () => setMode("signup"));

  document.getElementById("authForm").addEventListener("submit", (event) => {
    event.preventDefault();
    notice.textContent = "Preview only: FoxID is not connected yet. No account was created, and your details were not sent or saved. The live sign-in will be enabled after the server is deployed and configured.";
    notice.hidden = false;
  });

  document.getElementById("togglePassword").addEventListener("click", (event) => {
    const isPassword = password.type === "password";
    password.type = isPassword ? "text" : "password";
    event.currentTarget.textContent = isPassword ? "Hide" : "Show";
    event.currentTarget.setAttribute("aria-label", isPassword ? "Hide password" : "Show password");
  });

  document.getElementById("videoLandButton").addEventListener("click", () => {
    notice.textContent = "VideoLand sign-in is planned, but it has not been connected yet.";
    notice.hidden = false;
  });

  document.getElementById("languageButton").addEventListener("click", (event) => {
    event.currentTarget.textContent = event.currentTarget.textContent === "EN" ? "FA" : "EN";
    notice.textContent = "The language selector is a visual preview; Persian translations are not added yet.";
    notice.hidden = false;
  });

  document.getElementById("authForm").addEventListener("input", () => {
    if (!notice.hidden) notice.hidden = true;
  });

  document.getElementById("backButton").addEventListener("click", () => {
    chatView.classList.add("hidden");
    authView.classList.remove("hidden");
  });

  document.getElementById("messageForm").addEventListener("submit", (event) => {
    event.preventDefault();
    const input = document.getElementById("messageInput");
    const value = input.value.trim();
    if (!value) return;
    const row = document.createElement("div");
    row.className = "message-row own";
    const wrap = document.createElement("div");
    wrap.className = "bubble-wrap";
    const bubble = document.createElement("div");
    bubble.className = "bubble";
    bubble.textContent = value;
    const time = document.createElement("time");
    time.textContent = "Just now";
    wrap.append(bubble, time);
    row.append(wrap);
    document.getElementById("messages").append(row);
    input.value = "";
    document.getElementById("messages").scrollTop = document.getElementById("messages").scrollHeight;
  });

  document.querySelector(".tiny-add").addEventListener("click", () => {
    alert("New conversations will be available when the live messaging backend is connected.");
  });

  // This button opens a local-only chat preview; it never authenticates the visitor.
  const previewButton = document.createElement("button");
  previewButton.type = "button";
  previewButton.className = "preview-launch";
  previewButton.textContent = "Preview chat interface";
  previewButton.addEventListener("click", () => {
    authView.classList.add("hidden");
    chatView.classList.remove("hidden");
  });
  document.querySelector(".auth-card").append(previewButton);
})();