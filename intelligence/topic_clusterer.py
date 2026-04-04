from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity
import yaml
from intelligence.database import get_all_circulars, update_cluster_id

def load_threshold() -> float:
    try:
        with open('config.yaml', 'r') as f:
            config = yaml.safe_load(f)
            return config.get('tfidf', {}).get('topic_similarity_threshold', 0.35)
    except Exception:
        return 0.35

def assign_topic_cluster(new_circular_id: int, new_text: str):
    circulars = get_all_circulars()
    # Filter out the new one from history comparison
    history = [c for c in circulars if c['id'] != new_circular_id and c.get('full_text')]
    
    if not history:
        update_cluster_id(new_circular_id, 1)
        return
        
    corpus = [c['full_text'] for c in history]
    corpus.append(new_text)
    
    vectorizer = TfidfVectorizer(max_features=1000, stop_words='english')
    try:
        tfidf_matrix = vectorizer.fit_transform(corpus)
        new_vector = tfidf_matrix[-1]
        history_vectors = tfidf_matrix[:-1]
        
        similarities = cosine_similarity(new_vector, history_vectors)[0]
        max_sim_idx = similarities.argmax()
        max_sim = similarities[max_sim_idx]
        
        threshold = load_threshold()
        
        if max_sim >= threshold:
            existing_cluster = history[max_sim_idx].get('topic_cluster_id')
            assigned_cluster = existing_cluster if existing_cluster is not None else max(
                (c.get('topic_cluster_id') or 0 for c in history)
            ) + 1
        else:
            assigned_cluster = max((c.get('topic_cluster_id') or 0 for c in history), default=0) + 1
            
        update_cluster_id(new_circular_id, assigned_cluster)
        
    except ValueError:
        # Fallback if empty vocabulary
        update_cluster_id(new_circular_id, 1)
