import numpy as np

from detection.cnn_data_prep import _preprocess
from detection.cnn_finetune import build_model
from detection.cnn_inference_hook import CNNInferenceHook, ConfirmedEvent

def test_zero_events_means_zero_inference_calls():

    model = build_model(pretrained=False)
    hook = CNNInferenceHook(model, preprocess_fn=_preprocess)

    for _ in range(300):
        pass

    assert hook.inference_count == 0

def test_confirmed_event_triggers_exactly_one_inference():
    model = build_model(pretrained=False)
    hook = CNNInferenceHook(model, preprocess_fn=_preprocess)

    frame = np.random.randint(0, 255, (240, 320, 3), dtype=np.uint8)
    event = ConfirmedEvent(node_id="node_A", frame=frame, timestamp=1000.0)

    result = hook.notify_confirmed_event(event)

    assert hook.inference_count == 1
    assert "predicted_class_idx" in result
    assert len(result["probs"]) == 3

if __name__ == "__main__":
    test_zero_events_means_zero_inference_calls()
    test_confirmed_event_triggers_exactly_one_inference()
    print("ticket #39 checks passed")
