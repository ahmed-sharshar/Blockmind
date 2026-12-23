#!/bin/bash
# Rescore every shipped model answer and rebuild the reports, then compare them with the shipped reference reports.
# No GPU and no API calls. Run from anywhere; about an hour on a multi-core machine (the reports run in parallel).
#
#   bash scripts/reproduce_scores.sh
#
# Outputs (git-ignored): results/scores/reproduced/<report>/ and results/agreement/reproduced/ (+ balanced/).
# Environments: PYS = the scoring environment (requirements/stats.txt), PY = the main one (requirements.txt).
#
# Reports: plain accuracy as in the pre-registered analysis plan (stage1_open16, stage1_all, stage2_open, stage2_all)
# and balanced accuracy, the mean of the per-class accuracies, behind every number in the paper (stage1_all_balanced,
# stage2_all_balanced, and the two shortcut references stage2_shortcuts_{side_rule,majority}_balanced). Two settings of
# the paper are scored on their own: stage1_paper (thermal mass without textiles) and questions_paper (warm after dark
# on the pairs whose ranges do not overlap). Then the paper's further analyses: added_arms, paper_evidence,
# paper_analyses, paper_checks.
set -u
cd "$(dirname "$0")/.."
PYS=${PYS:-.venv_stats/bin/python}
PY=${PY:-.venv/bin/python}
R=results
B=$R/baselines
REF=$R/scores/reference
OUT=$R/scores/reproduced
mkdir -p "$OUT"

# the 16 open Stage 1 configurations of the pre-registered comparisons
OPEN16="qwen36_35b_a3b_fp8 qwen36_35b_a3b_fp8_think qwen36_27b_fp8 qwen36_27b_fp8_think minicpmv47_35b_a3b_fp8
minicpmv47_35b_a3b_fp8_think glm46v_flash glm46v_flash_think ovis25_9b ovis25_9b_think internvl35_14b
internvl35_14b_think kimivl_a3b_thinking2506_freetext kimivl_a3b_instruct_freetext molmo2_8b llavaov15_8b"

# The added arms (scripts/final_added_arms.py) have their own scores (final_added_arms_scores.py) and stay out of the
# reports here, whose cut-off tables count every answer they are given.
arms() {      # $1 = a model's folder: its arms without the added ones
  for a in "$1"/*/; do
    case "$(basename "$a")" in wording_*|named_photo|rule_stated) ;; *) echo -n "${a%/} " ;; esac
  done
}
s1_runs() {   # $1 = open | all: the main run and every robustness arm of each configuration
  for d in $R/stage1/*/; do
    cfg=$(basename "$d")
    if [ "$1" = all ] || [[ " $(echo $OPEN16) " == *" $cfg "* ]]; then arms "${d%/}"; fi
  done
}
s2_runs() {   # $1 = open | all: Stage 2 walks and question sets, every arm of each model
  for d in $R/stage2/*/ $R/questions/*/; do
    case "$(basename "$d")" in gpt-*|claude-*|gemini-*) [ "$1" = all ] && arms "${d%/}" ;; *) arms "${d%/}" ;; esac
  done
}

echo "scoring the reports in parallel ..."
score() {   # $1 = report name, the rest = final_score.py arguments
  local name=$1; shift
  $PYS -u scripts/final_score.py score "$@" --split test --out $OUT/$name > $OUT/$name.log 2>&1
}
score stage1_open16 --runs $(s1_runs open) --stages s1 --reference minicpmv47_35b_a3b_fp8_think &
score stage1_all --runs $(s1_runs all) --stages s1 --reference minicpmv47_35b_a3b_fp8_think &
score stage1_all_balanced --balanced-all --runs $(s1_runs all) --stages s1 --reference minicpmv47_35b_a3b_fp8_think &
score stage2_open --runs $(s2_runs open) --stages s2,q --reference minicpmv47_35b_a3b_fp8 &
score stage2_all --runs $(s2_runs all) --stages s2,q --reference minicpmv47_35b_a3b_fp8 &
score stage2_all_balanced --balanced-all --runs $(s2_runs all) --stages s2,q --reference minicpmv47_35b_a3b_fp8 &
score stage2_shortcuts_side_rule_balanced --balanced-all --runs $R/stage2 $B/side_rule/stage2 --stages s2 \
  --reference baseline:side_rule &
score stage2_shortcuts_majority_balanced --balanced-all --runs $(s2_runs all) $B/majority/stage2 $B/majority/questions \
  --stages s2,q --reference baseline:majority &
BM_S1_THERMAL_EXCLUDE=textile score stage1_paper --balanced-all --runs $(s1_runs all) --stages s1 \
  --reference minicpmv47_35b_a3b_fp8_think &
BM_Q_CLEAR_ONLY=warm_after_dark BM_Q_ONLY=warm_after_dark score questions_paper --balanced-all --runs $(s2_runs all) \
  --stages q --reference minicpmv47_35b_a3b_fp8 &
$PYS -u scripts/final_added_arms_scores.py --only wording --out $OUT/added_arms > $OUT/added_arms.wording.log 2>&1 &
$PYS -u scripts/final_added_arms_scores.py --only named --out $OUT/added_arms > $OUT/added_arms.named.log 2>&1 &
$PYS -u scripts/final_added_arms_scores.py --only rule --out $OUT/added_arms > $OUT/added_arms.rule.log 2>&1 &
$PYS -u scripts/final_paper_analyses.py --only textiles --out $OUT/paper_analyses > $OUT/paper_analyses.textiles.log 2>&1 &
$PYS -u scripts/final_paper_analyses.py --only heating,answered --out $OUT/paper_analyses > $OUT/paper_analyses.log 2>&1 &
$PYS -u scripts/final_paper_checks.py --only stage1 --out $OUT/paper_checks > $OUT/paper_checks.stage1.log 2>&1 &
wait

# Stage 1 review additions: the open 16 keep the pre-registered Holm p-values; the closed models' comparisons are
# Holm-corrected among themselves. Then the HTML report.
$PYS -u scripts/final_s1_review.py --scores $OUT/stage1_all --runs $(s1_runs all) \
  --frozen-scores $OUT/stage1_open16 > $OUT/stage1_all.review.log 2>&1
$PYS -u scripts/final_s1_review.py --balanced-all --scores $OUT/stage1_all_balanced --runs $(s1_runs all) \
  --frozen-scores $OUT/stage1_open16 > $OUT/stage1_all_balanced.review.log 2>&1
$PYS scripts/final_s1_report.py html --scores $OUT/stage1_all > $OUT/stage1_all.render.log 2>&1
BM_S1_THERMAL_EXCLUDE=textile $PYS -u scripts/final_s1_review.py --balanced-all --scores $OUT/stage1_paper \
  --runs $(s1_runs all) --frozen-scores $OUT/stage1_open16 > $OUT/stage1_paper.review.log 2>&1 &
BM_S1_THERMAL_EXCLUDE=textile $PYS -u scripts/final_paper_evidence.py --answered-both --s1-scores $OUT/stage1_paper \
  --s2-scores $OUT/stage2_all_balanced --out $OUT/paper_evidence > $OUT/paper_evidence.log 2>&1 &

# agreement between the three annotators (main environment); balanced/ = with the models' and annotators' material
# scores as balanced accuracy, as in the paper
$PY -u scripts/final_agreement.py --out results/agreement/reproduced > results/agreement/reproduced.log 2>&1 &
$PY -u scripts/final_agreement.py --balanced-all --out results/agreement/reproduced/balanced \
  > results/agreement/reproduced_balanced.log 2>&1 &
wait
# the two further annotators scored like models (these read the agreement step's per-cell answers)
$PYS -u scripts/final_paper_analyses.py --only humans --out $OUT/paper_analyses > $OUT/paper_analyses.humans.log 2>&1 &
$PYS -u scripts/final_paper_checks.py --only exposure,doors --out $OUT/paper_checks > $OUT/paper_checks.log 2>&1 &
wait

echo "comparing with the shipped reference reports ..."
$PY scripts/compare_scores.py $REF $OUT
$PY scripts/compare_scores.py results/agreement/reference results/agreement/reproduced
