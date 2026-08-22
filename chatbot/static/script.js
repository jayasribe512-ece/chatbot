async function sendMessage() {

    const input = document.getElementById("message");
    const message = input.value.trim();

    if (!message) return;

    const chatBox = document.getElementById("chat-box");

    chatBox.innerHTML += `
        <div class="user-message">${message}</div>
    `;

    input.value = "";

    const response = await fetch("/chat", {
        method: "POST",
        headers: {
            "Content-Type": "application/json"
        },
        body: JSON.stringify({
            message: message
        })
    });

    const data = await response.json();

    chatBox.innerHTML += `
        <div class="bot-message">${data.reply}</div>
    `;

    chatBox.scrollTop = chatBox.scrollHeight;
}

function quickMsg(text){
    document.getElementById("message").value = text;
}

document.getElementById("message")
.addEventListener("keypress", function(e){
    if(e.key==="Enter"){
        sendMessage();
    }
});