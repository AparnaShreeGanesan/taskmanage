const notifiedTaskIds = new Set();

function confirmDelete() {
  return confirm("Are you sure you want to delete this task?");
}

function playAlarm() {
  if (!window.AudioContext && !window.webkitAudioContext) {
    return;
  }

  const audioContext = new (window.AudioContext || window.webkitAudioContext)();
  const oscillator = audioContext.createOscillator();
  const gainNode = audioContext.createGain();

  oscillator.type = "sine";
  oscillator.frequency.value = 880;
  gainNode.gain.setValueAtTime(0.2, audioContext.currentTime);

  oscillator.connect(gainNode);
  gainNode.connect(audioContext.destination);
  oscillator.start();
  oscillator.stop(audioContext.currentTime + 1);
}

function requestNotificationPermission() {
  if (!("Notification" in window)) {
    return;
  }

  if (Notification.permission === "default") {
    Notification.requestPermission();
  }
}

function showReminder(task) {
  if (Notification.permission === "granted") {
    new Notification("Task due now", {
      body: `${task.title}${task.description ? ' — ' + task.description : ''}`,
      icon: "",
    });
  } else {
    alert(`Task due now: ${task.title}`);
  }
  playAlarm();
}

function checkDueTasks() {
  if (!Array.isArray(tasks)) {
    return;
  }

  const now = new Date();

  tasks.forEach((task) => {
    if (task.completed || !task.due_date || notifiedTaskIds.has(task.id) || !task.due_date.includes("T")) {
      return;
    }

    const due = new Date(task.due_date);
    if (Number.isNaN(due.getTime())) {
      return;
    }

    const diffSeconds = Math.round((due.getTime() - now.getTime()) / 1000);

    if (diffSeconds >= 0 && diffSeconds <= 60) {
      notifiedTaskIds.add(task.id);
      showReminder(task);
    } else if (due.getTime() < now.getTime() && now.getTime() - due.getTime() <= 60000) {
      notifiedTaskIds.add(task.id);
      showReminder(task);
    }
  });
}

function updateClock() {
  const clockElement = document.getElementById("clock");
  if (!clockElement) {
    return;
  }

  const now = new Date();
  const formatted = now.toLocaleTimeString([], { hour12: false });
  clockElement.textContent = formatted;
}

window.addEventListener("DOMContentLoaded", () => {
  updateClock();
  requestNotificationPermission();
  setInterval(updateClock, 1000);
  setInterval(checkDueTasks, 30000);
  checkDueTasks();
});
