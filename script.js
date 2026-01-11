/*
Title: script.js
Author: Chuka Nwokike (7934242)
Course: COMP 3010
Assignment: 2
Term: Fall 2025
*/

(function() {
  // Variables to track state
  let currentUser = null;
  let pollingInterval = null;
  let isFiltered = false;
  let isPolling = false;

  // Set UI for Logged in state
  function loggedInUI(username) {
    currentUser = username;
    document.getElementById("info").textContent = "Logged in as " + username;
    document.getElementById("loginOrRegister").style.display = "none";
    document.getElementById("logoutButton").style.display = "";
    document.getElementById("postMsg").style.display = "";
    document.getElementById("messagesBox").style.display = "";
  }

  // Set UI for Logged out state
  function loggedOutUI() {
    currentUser = null;
    document.getElementById("info").textContent = "Please Register/Login";
    document.getElementById("loginOrRegister").style.display = "";
    document.getElementById("logoutButton").style.display = "none";
    document.getElementById("postMsg").style.display = "none";
    document.getElementById("messagesBox").style.display = "none";
    document.getElementById("messages").innerHTML = "";
    document.getElementById("msgCount").value = "";
    stopPolling();
  }

  // Send request to server API
  function callServerApi(httpMethod, apiPath, reqBody = null) {
    return new Promise((resolve, reject) => {
      const xhr = new XMLHttpRequest();
      xhr.open(httpMethod, apiPath, true);
      xhr.withCredentials = true;

      if (reqBody) {
        xhr.setRequestHeader("Content-Type", "application/json");
      }

        xhr.onload = function() {
          let responseJson = null;
          if (xhr.responseText.trim()) {
            try {
              responseJson = JSON.parse(xhr.responseText);
            } catch (e) {
              console.warn("Invalid JSON response from server:", xhr.responseText);
            }
          }

          if (xhr.status >= 200 && xhr.status < 300) {
            resolve(responseJson);
          } else {
            let errorMsg = "HTTP " + xhr.status;
            if (responseJson && responseJson.error) {
               errorMsg = errorMsg + " - " + responseJson.error;
            }
            const err = new Error(errorMsg);
            err.status = xhr.status;
            reject(err);
          }
        };

        xhr.onerror = () => {
          reject(new Error(`Network error at API path: ${apiPath}`));
        };

        if (reqBody) {
          xhr.send(JSON.stringify(reqBody));
        } else {
          xhr.send(null);
        }
    });
}

  // Register
  async function register() {
    const username = document.getElementById("username").value.trim();
    const password = document.getElementById("password").value.trim();
    if (!username || !password) {
      return alert("Please enter both username and password");
    }

    try {
      const response = await callServerApi("CREATE", "/api/login", { user: username, pass: password });
      if (response && response.user) {
        alert("Registered successfully. Please log in.");
      } else {
        alert("Registration failed.");
      }
      } catch (err) {
        alert("Registration failed: " + (err.message || err));
      }
  }

  // Login
  async function login() {
    const username = document.getElementById("username").value.trim();
    const password = document.getElementById("password").value.trim();
    if (!username || !password) {
      return alert("Please enter both username and password");
    }

    try {
      const response = await callServerApi("POST", "/api/login", { user: username, pass: password });
      if (response && response.user) {
        document.getElementById("password").value = "";
        loggedInUI(response.user);
        getAllMessages();
        startPolling();
      } else {
        alert("Invalid credentials or login failed.");
      }
      } catch (err) {
        alert("Login failed: " + (err.message || err));
      }
  }

  // Logout
  async function logout() {
    try {
      await callServerApi("DELETE", "/api/login");
      loggedOutUI();
      stopPolling();
    } catch (err) {
     alert("Logout failed:" + (err.message || err));
    }
  }

  // Get all messages
  async function getAllMessages() {
    if (isFiltered || isPolling) return;
    try {
      isPolling = true;
      const response = await callServerApi("GET", "/api/messages");
      if (response && response.msgs) {
        renderMessages(response.msgs);
    }
    } catch (err) {
      alert("Polling messages failed: " + (err.message || err));
    } finally {
      isPolling = false;
    }
  }

  // Post message
  async function postMessage() {
    const message = document.getElementById("msg").value.trim();
    if (!message) {
      return alert("Please type a message");
    }

    try {
      await callServerApi("POST", "/api/messages", { msg: message });
      document.getElementById("msg").value = "";
      isFiltered = false;
      getAllMessages();
    } catch (err) {
      alert("Post message failed: " + (err.message || err));
    }
  }

  // Delete message
  async function deleteMessage(id, element) {
    try {
      await callServerApi("DELETE", "/api/messages/" + id);
      element.remove();
    } catch (err) {
      alert("Delete message failed: " + (err.message || err));
    }
  }

  // Filter messages
  async function filterMessages() {
    const count = parseInt(document.getElementById("msgCount").value.trim());
    if (!count || count < 1) {
      return alert("Enter a valid number");
    }
    stopPolling();
    isFiltered = true;

    try {
      const response = await callServerApi("GET", "/api/messages?last=" + count);
      if (response && response.msgs) {
        renderMessages(response.msgs);
      }
    } catch (err) {
      alert("Filter failed: " + (err.message || err));
    }
  }

  // Render messages
  function renderMessages(messages) {
    const container = document.getElementById("messages");
    container.innerHTML = "";

    messages.sort((a, b) => (b.time || 0) - (a.time || 0));

    messages.forEach(message => {
      const div = document.createElement("div");

      let dateAndTime = "(no time)";
      if (message.time) {
        const milliSec = Math.floor(message.time / 1e6);
        dateAndTime = new Date(milliSec).toLocaleString();
      }

      div.innerHTML = "<b>" + message.author + ":</b> " + message.msg + " (" + dateAndTime + ")";

      if (message.author === currentUser) {
        const deleteButton = document.createElement("button");
        deleteButton.textContent = "Delete";
        deleteButton.onclick = () => deleteMessage(message.id, div);
        div.appendChild(deleteButton);
      }

      container.append(div);
    });
  }

  // Clear filter
  async function clearFilter() {
    document.getElementById("msgCount").value = "";
    isFiltered = false;
    await getAllMessages();
    startPolling();
  }

  // Start polling messages every 2 seconds
  function startPolling() {
  if (pollingInterval) return;
    pollingInterval = setInterval(getAllMessages, 2000);
  }

  // Stop polling messages
  function stopPolling() {
    if (pollingInterval) {
      clearInterval(pollingInterval);
      pollingInterval = null;
    }
  }

  //  Listen for events and check if logged in when page loads
  window.addEventListener("DOMContentLoaded", async function() {
    document.getElementById("loginButton").onclick = login;
    document.getElementById("registerButton").onclick = register;
    document.getElementById("logoutButton").onclick = logout;
    document.getElementById("postButton").onclick = postMessage;
    document.getElementById("applyFilter").onclick = filterMessages;
    document.getElementById("clearFilter").onclick = clearFilter;

    try {
      const response = await callServerApi("GET", "/api/session");
      if (response && response.user) {
        loggedInUI(response.user);
        getAllMessages();
        startPolling();
        }
      } catch (err) {
        if (err.status === 401) {
          loggedOutUI();
        } else {
          alert("Session check failed: " + (err.message || err));
        }
      }
  });

})();