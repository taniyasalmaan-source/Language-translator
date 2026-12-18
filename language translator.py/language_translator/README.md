# Language Translator

A responsive web app that translates text using Google Cloud Translation, Azure AI Translator, or MyMemory. Choose the provider in the page; credentials for Google and Azure are read by Flask and never sent to the browser. MyMemory basic requests do not require an API key.

## Features

- Automatic source-language detection or a selected source language.
- Choose Google Cloud Translation, Azure AI Translator, or MyMemory.
- MyMemory requests are limited to 500 UTF-8 bytes per translation.
- Translation into 17 languages, including English, Hindi, Kannada, Tamil, Telugu, Malayalam, Bengali, Marathi, Gujarati, Punjabi, Spanish, French, German, Japanese, Chinese, Arabic, and Russian.
- 5,000-character input limit, live character counter, loading feedback, and clear error messages.
- Copy and clear actions, with a mobile-friendly layout.
- Automated tests using mocked API responses; no paid API key is needed to run tests.

## Technologies

Python, Flask, HTML, CSS, JavaScript, `requests`, `python-dotenv`, Google Cloud Translation API v2, and Azure Translator REST API v3.

## Project structure

```text
language_translator/
├── app.py
├── requirements.txt
├── .env.example
├── .gitignore
├── README.md
├── templates/
│   └── index.html
└── tests/
    └── test_app.py
```

## Setup on Windows

Open PowerShell in this project folder and create/activate a virtual environment:

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
```

If PowerShell prevents environment activation, you can instead use Command Prompt:

```bat
py -m venv .venv
.venv\Scripts\activate.bat
```

Install the dependencies:

```powershell
python -m pip install -r requirements.txt
```

## Configure a translation provider

Copy `.env.example` to `.env` in this folder:

```powershell
Copy-Item .env.example .env
```

Edit `.env` and fill in credentials for Google or Azure if you plan to use them. MyMemory's basic service needs no key or `.env` entry.

### Google Cloud Translation

1. In the [Google Cloud Console](https://console.cloud.google.com/), select or create a project and enable the **Cloud Translation API**.
2. Create an API key in **APIs & Services → Credentials** and restrict it to the Cloud Translation API. Since calls come from Flask, use a suitable server-side restriction; browser HTTP-referrer restrictions will not work.
3. Set `GOOGLE_TRANSLATE_API_KEY=your_actual_google_key` in `.env`, then select **Google Cloud Translation** in the app.

### Azure AI Translator

1. In the [Azure Portal](https://portal.azure.com/), create an **Azure AI Translator** resource.
2. From the resource's **Keys and Endpoint** page, copy one key and its region.
3. Set `AZURE_TRANSLATOR_KEY=your_actual_azure_key` and `AZURE_TRANSLATOR_REGION=your_resource_region` in `.env`, then select **Azure AI Translator** in the app. Use the resource region value exactly as shown in Azure.

An Azure key cannot be used with Google, or vice versa. Keep `.env` private; it is excluded by `.gitignore`. Never put keys in frontend code. Provider access, quota, and billing requirements depend on your cloud account. MyMemory has its own usage limits and service policies; it is a third-party service. The app does not provide simulated translations.

## Run the application

From the project folder, with the virtual environment activated:

```powershell
python app.py
```

Open <http://127.0.0.1:5000> in your browser. The Flask development server runs with debug mode disabled.

## Test

The automated tests use mock API responses and do not call Google or Azure or need API credentials:

```powershell
python -m unittest discover -s tests -v
```

For a live MyMemory translation without a Google or Azure key, start the app, select **MyMemory**, enter a short phrase such as `Good morning` (maximum 500 UTF-8 bytes), choose English as the source and Hindi or Kannada as the target, then click **Translate**. MyMemory also accepts automatic source detection. This makes a real network request and requires an internet connection; provider availability and limits apply.

For Google or Azure, configure that provider's credentials first, then select it in the app.

## Troubleshooting

- **Provider is not configured:** check that `.env` is beside `app.py`. Google requires `GOOGLE_TRANSLATE_API_KEY`; Azure requires both `AZURE_TRANSLATOR_KEY` and `AZURE_TRANSLATOR_REGION`. Restart Flask after editing `.env`.
- **Google rejects the key:** check that it is a Google Cloud API key, the Cloud Translation API is enabled, and the key is allowed to use that API.
- **Azure rejects the key:** check that the key and region belong to the same Azure AI Translator resource. An Azure portal login or general Azure key is not a Translator resource key.
- **Invalid credentials:** do not interchange Google and Azure keys; use the matching provider selection in the app.
- **MyMemory rejects a request:** keep input to 500 UTF-8 bytes or less and check the response message for service limits.
- **Rate-limited:** review the selected provider's quotas and policies, then retry later.
- **Connection or timeout error:** check your network connection and try again.
- **PowerShell activation is blocked:** use the Command Prompt activation command above, or set a process-only policy for the current PowerShell session with `Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass`.
- **Port 5000 is already in use:** close the other application using that port before starting this app.
