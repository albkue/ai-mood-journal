# LDA Topic Modeling Process Visualization

## 1. Overall Pipeline

```mermaid
graph LR
    A[Raw Journal Entries] --> B[Preprocessing]
    B --> C[Dictionary & Corpus]
    C --> D[LDA Training]
    D --> E[Topic Model]
    E --> F[Inference on New Entry]
    F --> G[Topic Classification]
```

## 2. Step-by-Step Detail

### Step 1: Input Documents
```
Doc 1: "I have no love"
Doc 2: "Work deadline stress"
Doc 3: "Family dinner happy"
Doc 4: "Gym workout tired"
```

### Step 2: Preprocessing
```
Doc 1: [have, love]
Doc 2: [work, deadline, stress]
Doc 3: [family, dinner, happy]
Doc 4: [gym, workout, tired]
```

### Step 3: Build Dictionary
```
ID  Word
0   have
1   love
2   work
3   deadline
4   stress
5   family
6   dinner
7   happy
8   gym
9   workout
10  tired
```

### Step 4: Convert to Bag-of-Words (BoW)
```
Doc 1: [(0,1), (1,1)]        → have(1), love(1)
Doc 2: [(2,1), (3,1), (4,1)] → work(1), deadline(1), stress(1)
Doc 3: [(5,1), (6,1), (7,1)] → family(1), dinner(1), happy(1)
Doc 4: [(8,1), (9,1), (10,1)]→ gym(1), workout(1), tired(1)
```

### Step 5: LDA Training (passes=10)

**Iteration 1 (Random Init):**
```
Topic 0: love(0.1), work(0.1), family(0.1), gym(0.1)...  ← random, mixed
Topic 1: have(0.1), deadline(0.1), dinner(0.1)...         ← random, mixed
```

**Iteration 5 (Learning):**
```
Topic 0: love(0.25), happy(0.20), family(0.15)     ← emotions/relationships
Topic 1: work(0.30), deadline(0.25), stress(0.20)   ← work stress
Topic 2: gym(0.35), workout(0.30), tired(0.15)      ← fitness
```

**Iteration 10 (Converged):**
```
Topic 0 (Love):      love(0.40), heart(0.15), care(0.12), romantic(0.10)
Topic 1 (Work):      work(0.35), deadline(0.20), boss(0.15), project(0.10)
Topic 2 (Health):    gym(0.30), workout(0.25), exercise(0.15), strong(0.10)
Topic 3 (Family):    family(0.30), dinner(0.20), home(0.15), parents(0.10)
```

## 3. Inference on New Entry

**New Entry:** `"I have no love"`

```
Tokenize: [have, love]
BoW: [(0,1), (1,1)]

LDA Inference:
  Topic 0 (Love):      0.85  ← dominant
  Topic 1 (Work):      0.05
  Topic 2 (Health):    0.05
  Topic 3 (Family):    0.05

Result: "Love & Affection" (85% confidence)
```

## 4. Document-Topic Matrix

| Document | Love | Work | Health | Family |
|----------|------|------|--------|--------|
| "I have no love" | **0.85** | 0.05 | 0.05 | 0.05 |
| "Work deadline stress" | 0.05 | **0.80** | 0.10 | 0.05 |
| "Family dinner happy" | 0.20 | 0.05 | 0.05 | **0.70** |
| "Gym workout tired" | 0.05 | 0.05 | **0.85** | 0.05 |

## 5. Topic-Word Distribution

| Topic | Word 1 | Word 2 | Word 3 | Word 4 | Word 5 |
|-------|--------|--------|--------|--------|--------|
| Love | love(0.40) | heart(0.15) | care(0.12) | romantic(0.10) | partner(0.08) |
| Work | work(0.35) | deadline(0.20) | boss(0.15) | project(0.10) | meeting(0.08) |
| Health | gym(0.30) | workout(0.25) | exercise(0.15) | strong(0.10) | fit(0.08) |
| Family | family(0.30) | dinner(0.20) | home(0.15) | parents(0.10) | together(0.08) |

## 6. Training Convergence

```
Pass 1:  Topics are random, low quality
Pass 3:  Topics start separating
Pass 5:  Clear topic boundaries emerge
Pass 10: Topics are stable and interpretable
```

**Coherence Score Over Passes:**
```
Pass 1:  0.25 (poor)
Pass 3:  0.42 (fair)
Pass 5:  0.58 (good)
Pass 10: 0.72 (very good)
```
