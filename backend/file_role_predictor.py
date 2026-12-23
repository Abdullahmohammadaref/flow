import os
import pickle
import pandas
from dataset_builder import extract_features

MODEL_PATH = os.path.join(
    os.path.dirname(os.path.abspath(__file__)),
    "ml_models",
    "logistic_regression_classifier.pkl",
)

_model_pipeline = None


def _get_model_pipeline():
    global _model_pipeline
    if _model_pipeline is None:
        with open(MODEL_PATH, "rb") as pkl_file:
            _model_pipeline = pickle.load(pkl_file)
    return _model_pipeline


def predict_files_roles(analyzed_project_graph):
    """
    :param: analyzed networkx project graph
    :return: analyzed networkx project graph with predicted file roles
    """
    model_pipeline = _get_model_pipeline()

    for node_name, node_data in analyzed_project_graph.nodes(data=True):
        if node_data["type"] != "LocalFile":
            continue
        prediction_probabilities = model_pipeline.predict_proba(pandas.DataFrame([extract_features(node_name, node_data)]).drop(columns=["file_url", "relative_path", "commit_hash", "repository_url", "file_role", "role_note", "domain", "repository_full_name", "github_status"]))[0]
        best_score = max(prediction_probabilities)

        if best_score >= 0.55:
            analyzed_project_graph.nodes[node_name]["file_role"] = model_pipeline.classes_[list(prediction_probabilities).index(best_score)]
        else:
            analyzed_project_graph.nodes[node_name]["file_role"] = "other"
        analyzed_project_graph.nodes[node_name]["file_role_prediction_confidence"] = float(best_score)

    return analyzed_project_graph
