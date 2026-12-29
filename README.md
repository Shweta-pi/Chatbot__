# 🤖 Smart Support Chatbot

An AI-powered conversational chatbot built using **Python, Django, and Google Gemini API**. It provides intelligent, context-aware responses to user queries across a wide range of topics, including education, technology, programming, general knowledge, and everyday questions.

The chatbot uses Generative AI to understand user messages and generate natural, meaningful responses through an interactive web interface.

## ✨ Features

- **AI-Powered Conversations:** Integrated Google Gemini API to generate dynamic and intelligent responses.
- **General-Purpose Assistance:** Answers questions about education, programming, technology, entertainment, career guidance, and more.
- **Context-Aware Responses:** Maintains conversation context to support natural follow-up questions.
- **Interactive Chat Interface:** Clean and responsive user interface built with HTML, CSS, and JavaScript.
- **Real-Time Communication:** Uses JavaScript Fetch API to exchange messages asynchronously with the Django backend.
- **Conversation Management:** Supports clearing chat conversations.
- **Secure API Configuration:** Stores Gemini API credentials using environment variables.
- **Error Handling:** Handles API failures, request timeouts, and invalid requests.

## 🛠️ Technologies Used

| Technology | Purpose |
|---|---|
| Python | Backend programming |
| Django | Web framework and backend logic |
| Google Gemini API | Generative AI integration |
| HTML5 | Web page structure |
| CSS3 | Styling and responsive design |
| JavaScript | Chat interface and frontend interactions |
| Fetch API | Asynchronous frontend-backend communication |
| SQLite | Database for conversation storage |
| python-dotenv | Environment variable management |

## 📁 Project Structure

```text
smart-support-chatbot/
│
├── chatbot/
│   ├── migrations/
│   ├── templates/
│   │   └── chatbot/
│   │       └── index.html
│   ├── ai_service.py
│   ├── models.py
│   ├── views.py
│   ├── urls.py
│   └── tests.py
│
├── config/
│   ├── settings.py
│   ├── urls.py
│   ├── asgi.py
│   └── wsgi.py
│
├── .env.example
├── .gitignore
├── manage.py
├── requirements.txt
└── README.md
```

## ⚙️ Installation and Setup

Follow these steps to run the project locally.

### 1. Clone the repository

```bash
git clone https://github.com/Shweta-pi/Chatbot__.git
```

### 2. Navigate to the project directory

```bash
cd Chatbot__
```

### 3. Create a virtual environment

```bash
python -m venv venv
```

### 4. Activate the virtual environment

**Windows:**

```bash
venv\Scripts\activate
```

**macOS/Linux:**

```bash
source venv/bin/activate
```

### 5. Install dependencies

```bash
pip install -r requirements.txt
```

### 6. Configure environment variables

Create a `.env` file in the project root directory.

Add the following configuration:

```env
GEMINI_API_KEY=your_gemini_api_key_here
GEMINI_MODEL=gemini-3-flash-preview
```

Get your Gemini API key from [Google AI Studio](https://aistudio.google.com/).

**Important:** Never share or upload your actual API key to GitHub.

### 7. Apply database migrations

```bash
python manage.py migrate
```

### 8. Start the development server

```bash
python manage.py runserver
```

### 9. Open the application

Visit:

```text
http://127.0.0.1:8000/
```

Your Smart Support Chatbot is now ready to use!

## 🧠 How It Works

The application follows a simple client-server architecture.

1. The user enters a message through the chatbot interface.
2. JavaScript captures the message and sends it to the Django backend using the Fetch API.
3. Django receives the request and passes the message and conversation history to the AI service.
4. The AI service communicates with Google Gemini API using the configured API key.
5. Gemini processes the input and generates an appropriate response.
6. Django returns the AI-generated response to the frontend.
7. JavaScript displays the response in the chat interface.

## 🔐 Security

- API keys are stored in environment variables instead of being hardcoded.
- The `.env` file is excluded from version control using `.gitignore`.
- Backend API requests are handled through Django rather than exposing credentials in frontend JavaScript.
- Django's CSRF protection is used for POST requests.

## 🚀 Future Enhancements

- Add user authentication and individual chat sessions.
- Support multiple independent conversations.
- Add chat history management.
- Implement voice input and text-to-speech.
- Support file uploads and document-based question answering.
- Deploy the application to a cloud hosting platform.

## 👩‍💻 Author

**Shweta Singh**

MCA Student | Aspiring Software Developer

- GitHub: [Shweta-pi](https://github.com/Shweta-pi)
- Project Repository: [Smart Support Chatbot](https://github.com/Shweta-pi/Chatbot__)

---

⭐ If you find this project interesting, consider giving the repository a star!

**Built with Python, Django, and Generative AI.**
