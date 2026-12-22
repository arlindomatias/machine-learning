# Interpreting strict development predictions

## What the error profiles measure

The [profiles](../results/error_profiles.tsv) summarize the original, unscaled
descriptors within each prediction outcome at the descriptive threshold of
0.5. There is one out-of-fold prediction per development structure for each
of the four procedures. No abstention filter is applied. Compare false
positives with true negatives and false negatives with true positives to
hold the observed class fixed. Counts repeat across descriptor rows and
must not be summed over descriptors.

The same twelve descriptors describe all four models' errors. The SVM and
tree ensembles do not directly use those twelve columns. A difference
between outcome groups does not establish which features drove a prediction.

## What the logistic attributions measure

For each scaffold fold, the logistic reference uses the original training
rows and settings, including the training-only scaler. Let `z` denote the
model inputs after scaling, `mu` their training mean, and `beta` the fitted
coefficients. The additive decomposition on the BBB+ log-odds scale is:

```
base = intercept + dot(beta, mu)
contribution[j] = beta[j] * (z[j] - mu[j])
probability = sigmoid(base + sum(contribution))
```

For a linear model these are exact interventional SHAP contributions. This
uses the marginal training distribution as background, without conditioning
on the other descriptors or bits. A bit can contribute even when absent.
The mean absolute contribution describes magnitude, not direction. Signed
means in the [table](../results/linear_shap.tsv) group validation rows by
their observed class; they are not coefficients. Fold means use different
training backgrounds and fitted coefficients.

The [original run](http://127.0.0.1:5000/#/experiments/5/runs/4449750cc58c4b52845817eeba72e7a9)
records two checks: predicted probabilities versus the frozen logistic
predictions and probabilities reconstructed from the additive decomposition
versus those same predictions. Only aggregate tables were saved. A full
numerical regeneration of individual attributions requires a logistic replay.

Independent review reproduced all 192 profile rows from frozen predictions
and checked the linear formula by enumerating coalitions on synthetic data.
Reconstructed centered logits agreed within 8 × 10⁻¹² on development rows.
The table does not store absolute fold intercepts or base values, so the
absolute replay check relies on the archived MLflow run.

## Morgan folding collisions

The mapper regenerates the radius-2 chiral Morgan fingerprint for each of
the 1,832 strict development structures and checks it against FS05 and the
fingerprint portion of FS07. For each atom center and radius, it compares
the RDKit sparse identifier modulo 2,048 with the bit assigned by the folded
generator. It does not use class labels to select environments.

The [bit table](../results/morgan_bits.tsv) separates three quantities:

- `n_structures`: structures with the bit on, counted once each.
- `n_identifiers`: distinct sparse identifiers mapped to this bit across the
  development set. Different identifiers can occur in different molecules.
- `n_multi_identifier_structures`: structures with at least two distinct
  identifiers for this bit in the **same** molecule. Repeated occurrences of
  a single identifier do not qualify.

Of 2,048 bits, 2,038 were active. Of those, 1,994 received multiple sparse
identifiers; 214 had a within-molecule collision in at least one structure.
A sparse identifier is itself a hash, not a unique chemical identity. These
counts measure observed folding ambiguity, not every possible collision.

The [examples](../results/morgan_environments.tsv) cover the top twelve
Morgan bits ranked by mean absolute SHAP, breaking ties by ascending bit.
Each row describes an identifier and radius. `n_occurrences` counts center
assignments, while `n_structures` counts distinct structures for that row.
Rows can overlap; their structure counts must not be added to estimate bit
prevalence. The fragment SMILES marks the center with `:1`. A radius-zero
example depicts only the central atom; omitted bonds can change how the
fragment reads in isolation. `example_radius` can be smaller than `radius`
to avoid displaying a whole molecule. The examples are illustrations, not
standalone compounds or unique substructure definitions.

For example, bit 807 occurs in 1,106 structures. Two of its six identifiers
have radius-zero examples `[C:1]` and `[OH:1]`, observed in 832 and 637
structures respectively. In contrast, one identifier for bit 650 occurs in
1,221 of its 1,224 carriers, despite ten identifiers mapping to the bit.
Neither a dominant example nor a high attribution identifies a causal group.

Independent review reproduced all 2,048 bit rows, 80 environment rows and
the plotted values. Making the plot's tie-break explicit by bit number
left the plot and both tables byte-identical.

## Reproduction

Restore the frozen development snapshot, strict predictions, calibration
table and [MLflow server](tracking.md). Inspect the restricted dry run first.
Executing the target with missing outputs reconstructs the logistic fits.

```sh
snakemake -n logs/interpretation.run --use-conda --cores 1 --allowed-rules interpretation
```

With the reviewed SHAP table and original tracking run restored, replay
mapping separately. This step does not fit models.

```sh
snakemake logs/morgan_audit.run --use-conda --cores 1 \
  --allowed-rules morgan_environments track_morgan_audit
```

## Nonlinear procedures

The original nested searches saved predictions, selected parameters and
calibration settings, not fitted estimators. For each outer fold, the replay
checks the archived search against its MLflow child, recovers the original
seed and fits only the selected pipeline. The original structural groups
are reconstructed from all four frozen representations. Any sigmoid
calibration uses grouped predictions within the training data. The maximum
absolute difference from the frozen validation probabilities must be at
most 10⁻⁸ before computing importance. See the [15 replay checks](../results/nonlinear_replay.tsv).

### Forests: attribution to MACCS keys

Tree SHAP uses the fitted trees' training path counts as background. It
decomposes the probability of the positive class **before calibration**.
The probability reconstructed from the base value and all contributions
is checked against the forest prediction. This is separate from the check
against the final out-of-fold probabilities. Extra Trees used a sigmoid in
folds 1 and 3, while Random Forest did not use a calibrator in any fold.
The mean absolute contribution describes magnitude, not whether a key
raises or lowers a prediction. Correlated and overlapping keys can share
attribution. The [key dictionary](../results/maccs_dictionary.tsv) identifies
the RDKit patterns and exceptions; a key number is not a Morgan bit number.
For SMARTS rows the number of distinct matches must **exceed** the recorded
threshold. Column 0 is reserved and the isotope key 1 is not implemented.
Key 125 counts whether more than one ring has only aromatic bonds, and key
166 denotes more than one connected fragment. The dictionary audit matched
all 167 columns on all 1,832 structures against both RDKit and frozen FS04.

### SVM: permutation of Morgan bits

For each bit, shuffle its values among validation structures in the same
fold, keeping the fitted classifier, calibration and all other bits fixed.
Subtract the original Brier loss from the perturbed loss. A positive change
indicates worse probability predictions after permutation. An inactive or
constant bit cannot change predictions in that fold. Negative values are
possible. Permutation can break correlations and produce vectors that do
not correspond to any molecule.

For binary vectors, toggling one bit changes the squared distance to each
support vector by exactly +1 or −1. The implementation updates the RBF kernel
for both possible bit states and applies the original sigmoid. It checks the
original scores, probabilities and a sample of toggles against direct model
calls. Each fold uses NumPy `default_rng(20261220 + fold)`, with repetitions
outermost and one permutation per bit in ascending order, including constants.

For each of 30 repetitions, combine the five fold losses weighted by fold
size. Report the mean and sample standard deviation of those changes. This
standard deviation measures shuffle variability only, not uncertainty from
sampling compounds, tuning or refitting. Use the same fold-size weighting
for mean absolute tree attributions.

### Comparing rankings

Rank features by descending importance, breaking ties by ascending key or
bit number. Compare the two forests on MACCS and the SVM with the linear
reference on Morgan. The latter comparison uses different measures:
permutation loss versus mean absolute log-odds contribution. A shared rank
does not imply agreement in direction, and a shared bit can encode multiple
environments. Neither ranking establishes a mechanism of transport.

Independent review checked the 15 replay records, the original settings,
the separation of 987 structural components and the five archived artifacts.
The optimized permutation calculation agreed with explicit shuffles on
synthetic data within 2.53 × 10⁻¹⁶ in Brier change. The reviewer reproduced
the key definitions and ranking plot. Replay parity and tree additivity
on development data were checked against archived records without refitting.
The aggregate tables do not retain individual SHAP values or all 30 draws.

```sh
snakemake logs/nonlinear.run --use-conda --cores 1 \
  --allowed-rules maccs_dictionary nonlinear_replay nonlinear_summary
```
