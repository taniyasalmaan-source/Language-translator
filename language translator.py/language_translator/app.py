import os
from html import unescape

import requests
from dotenv import load_dotenv
from flask import Flask, jsonify, render_template, request
from werkzeug.exceptions import RequestEntityTooLarge

load_dotenv()

TRANSLATE_API_URL = "https://translation.googleapis.com/language/translate/v2"
AZURE_TRANSLATE_API_URL = "https://api.cognitive.microsofttranslator.com/translate"
MYMEMORY_TRANSLATE_API_URL = "https://api.mymemory.translated.net/get"
API_TIMEOUT = (3, 15)
AUTO_DETECT = "auto"
SUPPORTED_PROVIDERS = {"google", "azure", "mymemory"}
PROVIDER_NAMES = {
    "google": "Google",
    "azure": "Microsoft Azure",
    "mymemory": "MyMemory",
}
SUPPORTED_LANGUAGES = [
    {"code": "en", "name": "English"},
    {"code": "hi", "name": "Hindi"},
    {"code": "kn", "name": "Kannada"},
    {"code": "ta", "name": "Tamil"},
    {"code": "te", "name": "Telugu"},
    {"code": "ml", "name": "Malayalam"},
    {"code": "bn", "name": "Bengali"},
    {"code": "mr", "name": "Marathi"},
    {"code": "gu", "name": "Gujarati"},
    {"code": "pa", "name": "Punjabi"},
    {"code": "es", "name": "Spanish"},
    {"code": "fr", "name": "French"},
    {"code": "de", "name": "German"},
    {"code": "ja", "name": "Japanese"},
    {"code": "zh-CN", "name": "Chinese (Simplified)"},
    {"code": "ar", "name": "Arabic"},
    {"code": "ru", "name": "Russian"},
]
SUPPORTED_LANGUAGE_CODES = {language["code"] for language in SUPPORTED_LANGUAGES}

app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = 32 * 1024


@app.errorhandler(RequestEntityTooLarge)
def handle_request_too_large(_error):
    return jsonify(error="The request is too large. Text must not exceed 5,000 characters."), 413


@app.get("/")
def index():
    return render_template(
        "index.html",
        languages=SUPPORTED_LANGUAGES,
        auto_detect=AUTO_DETECT,
    )


@app.post("/translate")
def translate():
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return jsonify(error="Send a valid JSON request."), 400

    text = data.get("text")
    source_language = data.get("sourceLanguage")
    target_language = data.get("targetLanguage")
    provider = data.get("provider", "google")

    if not isinstance(text, str):
        return jsonify(error="The text field is required and must be a string."), 400
    if not text.strip():
        return jsonify(error="Enter some text to translate."), 400
    if len(text) > 5000:
        return jsonify(error="Text must not exceed 5,000 characters."), 400
    if not isinstance(source_language, str):
        return jsonify(error="Choose a source language or select automatic detection."), 400
    if source_language != AUTO_DETECT and source_language not in SUPPORTED_LANGUAGE_CODES:
        return jsonify(error="The selected source language is not supported."), 400
    if not isinstance(target_language, str):
        return jsonify(error="Choose a target language."), 400
    if target_language not in SUPPORTED_LANGUAGE_CODES:
        return jsonify(error="The selected target language is not supported."), 400
    if not isinstance(provider, str) or provider not in SUPPORTED_PROVIDERS:
        return jsonify(error="Choose Google Cloud Translation, Microsoft Azure, or MyMemory."), 400

    api_key = None
    if provider == "google":
        api_key = os.getenv("GOOGLE_TRANSLATE_API_KEY")
        if not api_key:
            return jsonify(error="Google Translation is not configured. Add GOOGLE_TRANSLATE_API_KEY to the .env file."), 503
        url = TRANSLATE_API_URL
        params = {"key": api_key}
        headers = None
        payload = {"q": text, "target": target_language, "format": "text"}
        if source_language != AUTO_DETECT:
            payload["source"] = source_language
    elif provider == "azure":
        api_key = os.getenv("AZURE_TRANSLATOR_KEY")
        region = os.getenv("AZURE_TRANSLATOR_REGION")
        if not api_key or not region:
            return jsonify(
                error="Azure Translator is not configured. Add AZURE_TRANSLATOR_KEY and AZURE_TRANSLATOR_REGION to the .env file."
            ), 503
        url = AZURE_TRANSLATE_API_URL
        params = {"api-version": "3.0", "to": target_language}
        if source_language != AUTO_DETECT:
            params["from"] = source_language
        headers = {
            "Ocp-Apim-Subscription-Key": api_key,
            "Ocp-Apim-Subscription-Region": region,
            "Content-Type": "application/json",
        }
        payload = [{"Text": text}]
    else:
        if len(text.encode("utf-8")) > 500:
            return jsonify(error="MyMemory accepts up to 500 bytes of text per request."), 400
        url = MYMEMORY_TRANSLATE_API_URL
        source_code = "autodetect" if source_language == AUTO_DETECT else source_language
        params = {"q": text, "langpair": f"{source_code}|{target_language}"}
        headers = None
        payload = None

    try:
        if provider == "mymemory":
            api_response = requests.get(url, params=params, timeout=API_TIMEOUT)
        else:
            request_options = {
                "params": params,
                "json": payload,
                "timeout": API_TIMEOUT,
            }
            if headers is not None:
                request_options["headers"] = headers
            api_response = requests.post(url, **request_options)
    except requests.Timeout:
        return jsonify(error=f"{PROVIDER_NAMES[provider]} Translation timed out. Please try again."), 504
    except requests.ConnectionError:
        return jsonify(error=f"Could not connect to {PROVIDER_NAMES[provider]} Translation. Check your internet connection."), 502
    except requests.RequestException:
        return jsonify(error="A network error interrupted the translation request."), 502

    if api_response.status_code != 200:
        if api_response.status_code in (401, 403):
            if provider == "mymemory":
                message = "MyMemory rejected the request."
            else:
                message = f"{PROVIDER_NAMES[provider]} rejected the API credentials or the translation service is not enabled."
        elif api_response.status_code == 429:
            message = f"{PROVIDER_NAMES[provider]} Translation is temporarily rate-limited. Please try again later."
        else:
            message = f"{PROVIDER_NAMES[provider]} Translation could not complete the request. Check your configuration and try again."
        try:
            error_data = api_response.json()
        except (ValueError, TypeError):
            error_data = None
        if isinstance(error_data, dict):
            provider_error = error_data.get("error")
            detail = provider_error.get("message") if isinstance(provider_error, dict) else None
            if not detail:
                detail = error_data.get("responseDetails")
            if isinstance(detail, str) and detail.strip():
                detail = detail.strip()
                if api_key:
                    detail = detail.replace(api_key, "[redacted]")
                detail = detail[:300]
                message = f"{message} Provider says: {detail}"
        return jsonify(error=message), 502

    try:
        response_data = api_response.json()
        if provider == "google":
            translated_text = response_data["data"]["translations"][0]["translatedText"]
        elif provider == "azure":
            translated_text = response_data[0]["translations"][0]["text"]
        else:
            if not isinstance(response_data, dict):
                return jsonify(error="MyMemory returned an unexpected response."), 502
            response_status = response_data.get("responseStatus")
            if response_status not in (200, "200"):
                details = response_data.get("responseDetails")
                if isinstance(details, str) and details.strip():
                    return jsonify(error=f"MyMemory could not translate this text: {details[:300]}"), 502
                return jsonify(error="MyMemory did not accept the translation request."), 502
            translated_text = response_data["responseData"]["translatedText"]
    except (ValueError, KeyError, IndexError, TypeError):
        return jsonify(error=f"{PROVIDER_NAMES[provider]} Translation returned an unexpected response."), 502

    if not isinstance(translated_text, str):
        return jsonify(error=f"{PROVIDER_NAMES[provider]} Translation returned an unexpected response."), 502

    return jsonify(translatedText=unescape(translated_text))


if __name__ == "__main__":
    app.run(debug=False)
