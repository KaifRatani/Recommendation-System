from flask import Flask, request, jsonify
import pandas as pd
import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import linear_kernel
from ast import literal_eval
import warnings
warnings.filterwarnings('ignore')

app = Flask(__name__)

def load_data():
    md = pd.read_csv('data/movies_metadata.csv', low_memory=False, nrows=5000)
    md = md.dropna(subset=['title'])
    md['id'] = md['id'].astype(str)

    credits = pd.read_csv('data/credits.csv', nrows=5000)
    keywords = pd.read_csv('data/keywords.csv', nrows=5000)

    credits['id'] = credits['id'].astype(str)
    keywords['id'] = keywords['id'].astype(str)

    md = md.merge(credits, on='id')
    md = md.merge(keywords, on='id')

    md['genres'] = md['genres'].fillna('[]').apply(literal_eval).apply(
        lambda x: [i['name'] for i in x] if isinstance(x, list) else [])

    md['year'] = pd.to_datetime(md['release_date'], errors='coerce').dt.year

    md['director'] = md['crew'].apply(
        lambda x: next((i['name'] for i in literal_eval(x) if i['job'] == 'Director'), ''))

    md['keywords'] = md['keywords'].apply(literal_eval).apply(
        lambda x: [i['name'] for i in x][:3])

    md['cast'] = md['cast'].apply(literal_eval).apply(
        lambda x: [i['name'] for i in x][:3])

    md['features'] = md.apply(
        lambda x: ' '.join(x['genres']) + ' ' + 
                 ' '.join(x['keywords']) + ' ' + 
                 ' '.join(x['cast']) + ' ' + 
                 x['director'], axis=1)
    
    return md

md = load_data()
tfidf = TfidfVectorizer(stop_words='english', max_features=5000)
tfidf_matrix = tfidf.fit_transform(md['features'])
cosine_sim = linear_kernel(tfidf_matrix, tfidf_matrix)
indices = pd.Series(md.index, index=md['title']).drop_duplicates()

def get_recommendations(title, n=5):
    try:
        idx = indices[title]
        sim_scores = list(enumerate(cosine_sim[idx]))
        sim_scores = sorted(sim_scores, key=lambda x: x[1], reverse=True)
        movie_indices = [i[0] for i in sim_scores[1:n+1]]

        recommendations = md.iloc[movie_indices][['title', 'vote_average', 'year', 'genres', 'overview']]
        recommendations['genres'] = recommendations['genres'].apply(lambda x: ', '.join(x))
        
        return recommendations.to_dict('records')
    except KeyError:
        return []

@app.route('/recommend', methods=['POST'])
def recommend():
    data = request.get_json()
    title = data.get('title', '').strip()

    if not title:
        return jsonify({"error": "Movie title is required."}), 400

    recommendations = get_recommendations(title)
    if not recommendations:
        return jsonify({"error": f"No recommendations found for '{title}'."}), 404

    return jsonify({"recommendations": recommendations})

if __name__ == '__main__':
    app.run(debug=True)
