# Re-Ranking Candidate Facing

**Overview:** We want you to improve upon a baseline search pipeline over a subset of our off platform search data. We’ll provide you access to an indexed snapshot of around 200k rows. Then, we want to build a retrieval engine on that collection. To validate your results, you can use our private evaluation endpoint, which will give you a measure of whether your search results are good or not. 

Your goals:

1. **Query** a provided **Turbopuffer** (TPUF) collection of ~100K–200K user profiles.
2. Optionally **re‑rank** the initial hits using any approach you prefer (cross‑encoder, LTR features, rules, etc.).
3. **Evaluate** via our live API for each provided query config. **Please make sure you submit on all 10 configs.** 
4. **I repeat, please make sure you submit on all 10 configs.**

Relevant keys:

```jsx
TURBOPUFFER_API_KEY=<your-turbopuffer-key>
VOYAGE_API_KEY=<your-voyage-key>
OAI_KEY=<your-openai-key>
```
*(Store actual values in `.env`; do not commit them.)*

## 1. Resources

- **Read‑only TPUF collection** with embedded vectors and key metadata.
    - Schema
        - `_id` (Mongo ObjectId string)
        - `updated_at` (ISO-8601 timestamp)
        - `linkedin_id` (LinkedIn identifier)
        - `email` (string)
        - `name` (string)
        - `country` (string)
        - `vector` (embedding - 1024 dims based on re-rank summary and embedded using **voyage-3** by Voyager AI)
        - `rerankSummary` (consolidated bio/summary)
        - `education`, `experience` (lists of strings)
        - `deg_start_years` (string array, e.g., ["2012","2019"])
        - `deg_end_years` (string array, e.g., ["2015","2023"])
        - `deg_years` (bucketed duration strings)
        - `deg_degrees` (string array, e.g., ["Master's","Doctorate"])
        - `deg_schools` (normalized school names)
        - `deg_fos` (fields of study)
        - `exp_titles` (title list)
        - `exp_companies` (company list)
        - `exp_start_years` (per-experience start years)
        - `exp_end_years` (per-experience end years, "" if current)
        - `exp_years` (bucketed duration strings)
    - **Common Field Components:**
        - `yrs_[bucket]`: One of "1", "3", "5", "10", indicating duration in + format (e.g., "3" means 3+ years)
        - `start_[year]` and `end_[year]`: Start and end years (calendar year only). Fields can be empty (e.g., `end_`)
        - **Experience** (array)
            - Each experience string has the format:
                
                ```jsx
                yrs_[bucket]::title_[title]::company_[company]::start_[year]::end_[year]
                ```
                
            - `title_[title]`: Job title
            - `company_[company]`: Company name
        - **Education** (array)
            - Each education string has the format:
                
                ```jsx
                yrs_[bucket]::school_[school]::degree_[degree]::fos_[field_of_study]::start_[year]::end_[year]
                ```
                
            - `school_[school]`: School name
            - `degree_[degree]`: Degree obtained (standardized to valid degree types: "bachelor's", "master's", "mba", "jd", "doctorate", "certificate", "high school", "associate")
            - `fos_[field_of_study]`: Field of study
        - `rerank_summary` : A full text summary of their profile. The associated embedding of a profile is made by embedding this summary.

<aside>

[Example Turbopuffer Row](https://www.notion.so/Example-Turbopuffer-Row-2745392cc93e8077b74fe6a6d75ae2f9?pvs=21)

</aside>

## 2. How to query turbopuffer

[Turbopuffer Quickstart (1)](https://www.notion.so/Turbopuffer-Quickstart-1-2745392cc93e8026a9c5c0a1a6f62d0e?pvs=21)

## 3. Test queries

When developing, we recommend testing your search against the following queries. You’ll find that each of these has a natural language description, hard criteria, and soft criteria. You’re welcome to pass any combination of these inputs into the search system. In reality, we often have a query rewriting layer in our prod systems, which will rewrite all of them into an ideal query for our search layer. You can think of the hard criteria as must have requirements in the candidates that are surfaced. If these criteria aren’t met, then this person cannot be hired, which is really unideal. Soft criteria, I would think of as nice to haves. You should build your system to first optimize for the hard criteria and only then switch to thinking about soft criteria.

<aside>
▶️

https://docs.google.com/spreadsheets/d/1BggMRCZ0BBRhrhOJWAQqE_3FPO85E7fMVKF3I1d_S0Q/edit?gid=0#gid=0

</aside>

There are two kinds of queries: 

- **Public set queries**: these you’ll have access to immediately and you can use these to inform the design of your system. While you can technically overfit to these, please note that we will also have a private query set which you can’t see, which we’ll use to evaluate your performance.
- **Private Queries:** These queries you will not have access to until a second-stage live interview presentation if you make it past this round. The idea behind these queries is to see how your system does on queries that you haven’t seen before. 3 of these queries will mirror the public set. The other 7 are designed to test robustness to distribution shifts.

---

## 4. Evaluation **Endpoint**

You can evaluate your search system using this evaluation endpoint. Simply use your retrieval system to generate a ranked list of candidates for a given query. Then pass in the object ids of your best candidates (in sorted order) into the function below. For each of the queries, you will find that they also have an associated .yml linked. If you pass through this .yml into the endpoint below, it will evaluate the quality of your ranked candidates. Make sure you include your full name and the right config path to ensure we can grade your submission accurately.

<aside>

Use the same email address for the authorization header that you got your Mercor comms through

</aside>

```
POST https://mercor-dev--search-eng-interview.modal.run/evaluate
```

---

### **Headers**

```jsx
Content-Type: application/json
Authorization: <YOUR_EMAIL>
```

---

## **Request Body**

| **Field** | **Type** | **Description** |
| --- | --- | --- |
| config_path | string | Name of the `.yml` config file for the evaluation setup. |
| object_ids | array of string | Array of object IDs for the users that you are submitting that correspond to the `_id` field in the MongoDB `linkedin_data_subset` database. **Min of 1 and max of 10. Your private score submissions must include 10.** |

### **Example Body**

```jsx
{
  "config_path": "tax_lawyer.yml",
  "object_ids": [
    "67970d138a14699f1614c6b6",
    "679508a7a1a09a48feaadf0c"
  ]
}
```

---

[Examples](https://www.notion.so/Examples-2745392cc93e800386dccd960e574e51?pvs=21)

> Note: The service handles validation, caching, and scoring. Your focus is on correct invocation and result processing.
>



# Turbopuffer Quickstart (1)

```python
import turbopuffer
import voyageai

TURBOPUFFER_API_KEY="tpuf_wTbagsVtzNmVfzDm48lNeszzJdTaCOUF"
VOYAGE_API_KEY="pa-vNEmoJfc5evP_SSvpxIAj3uFzs9dfppEZkpx-3kOFZy"

# Make a Turbopuffer client
tpuf = turbopuffer.Turbopuffer(
    api_key=TURBOPUFFER_API_KEY,
    region="aws-us-west-2",
)

# Connect to the namespace
ns = tpuf.namespace("search-test-v4")

# Embed a query with Voyager
client = voyageai.Client(api_key=VOYAGE_API_KEY)
response = client.embed("software engineers", model="voyage-3")
embeddings = response.embeddings[0] # 1024 dim embedding

# Query Turbopuffer
result = ns.query(
    rank_by=("vector", "ANN", embeddings),
    top_k=10,
    include_attributes=True,
)

print(result.rows[0])
```


# Example Turbopuffer Row

```jsx
Row(id='67948b698d90554e6062a2c2', vector=[-0.012143825,3, 0.0072636427,...], deg_start_years=['2012', '2019'], deg_years=['3', '3'], deg_degrees=["Master's", 'Doctorate'], exp_years=['1', '0', '3', '0', '0', '0', '0', '0', '0'], email='', rerankSummary="bio: Postdoctoral Research...", exp_titles=['Postdoctoral Research Scientist', 'LEAP Momentum Fellow', 'Graduate Research Assistant', 'Summer Institute Fellow', 'Technical Office Engineer', 'Technical Office Engineer', 'Civil Engineer', 'Superintendent', 'Consultant'], deg_schools=['Ferdowsi University Of Mashhad', 'University Of South Carolina'], degrees=["yrs_3::school_Ferdowsi University Of Mashhad::degree_Master's::fos_Civil and Environmental Engineering::start_2012::end_2015", 'yrs_3::school_University Of South Carolina::degree_Doctorate::fos_Water Resources Engineering::start_2019::end_2023'], exp_start_years=['2024', '2023', '2019', '2022', '2014', '2013', '2010', '2012', '2023'], deg_end_years=['2015', '2023'], name='Mohammad Erfani', updated_at='2025-07-25T17:56:42.175000000Z', exp_companies=['Columbia University', 'Columbia University', 'University Of South Carolina', 'National Water Center - Office Of Water Prediction', 'Beton & Mashin Ghods Razavi', 'Beton Saz Mashhad', 'Hooshmand Sazeh Arvin Ara', 'Top Beton. Co', 'Salient'], country='United States', deg_fos=['Civil and Environmental Engineering', 'Water Resources Engineering'], exp_end_years=['', '2023', '2023', '2022', '2015', '2013', '2011', '2013', '2024'], experience=['yrs_1::title_Postdoctoral Research Scientist::company_Columbia University::start_2024::end_', 'yrs_0::title_LEAP Momentum Fellow::company_Columbia University::start_2023::end_2023', 'yrs_3::title_Graduate Research Assistant::company_University Of South Carolina::start_2019::end_2023', 'yrs_0::title_Summer Institute Fellow::company_National Water Center - Office Of Water Prediction::start_2022::end_2022', 'yrs_0::title_Technical Office Engineer::company_Beton & Mashin Ghods Razavi::start_2014::end_2015', 'yrs_0::title_Technical Office Engineer::company_Beton Saz Mashhad::start_2013::end_2013', 'yrs_0::title_Civil Engineer::company_Hooshmand Sazeh Arvin Ara::start_2010::end_2011', 'yrs_0::title_Superintendent::company_Top Beton. Co::start_2012::end_2013', 'yrs_0::title_Consultant::company_Salient::start_2023::end_2024'], linkedin_id='smhassanerfani')
```