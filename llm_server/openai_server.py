import json
import os
import time

from flask import Flask, jsonify, request

from llm import inference

app = Flask(__name__)


def _debug_io_enabled() -> bool:
    return os.getenv("LLM_SERVER_DEBUG_IO", "0").strip() == "1"


def map_openai_to_dev(model_name: str) -> str:
    mapping = {
        "gpt-4o": "dev-gpt-4o-gg",
        "gpt-4.1": "dev-gpt-41-longco-2025-04-14",
        "gpt-o3": "dev-o3-2025-04-16",
        "gpt-5": "dev-gpt-5-reasoning",
    }
    return mapping.get(model_name, model_name)


def process_request(data: dict) -> dict:
    if _debug_io_enabled():
        with open("test_request_config.json", "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2, ensure_ascii=False)

    model = map_openai_to_dev(data.get("model", "dev-gpt-4o-gg"))
    app.logger.info(f"Using model: {model}")

    response = inference(data, model)

    if _debug_io_enabled():
        with open("test_response_config.json", "w", encoding="utf-8") as f:
            snapshot = dict(data)
            snapshot["response"] = response.get("choices", [{}])[0]
            json.dump(snapshot, f, indent=2, ensure_ascii=False)

    return response


@app.route('/chat/completions', methods=['POST'])
def chat_completions():
    data = request.get_json(force=True)
    try:
        response = process_request(data)
        return jsonify(response), 200
    except Exception as e:
        app.logger.warning(f"First attempt failed: {e}, retrying...")
        time.sleep(1)

        if "context_length_exceeded" in str(e):
            return jsonify({"error": "context_length_exceeded: Message too long, please reduce the length."}), 400

        try:
            response = process_request(data)
            return jsonify(response), 200
        except Exception as e2:
            app.logger.error(f"Second attempt failed: {e2}")
            if "context_length_exceeded" in str(e2):
                return jsonify({"error": "context_length_exceeded: Message too long, please reduce the length."}), 400
            return jsonify({"error": str(e2)}), 500


if __name__ == '__main__':
    app.run(port=5000)
