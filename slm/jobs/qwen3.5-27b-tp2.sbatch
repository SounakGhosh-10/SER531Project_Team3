#!/bin/bash
#SBATCH -A grp_bshettah
#SBATCH -p public
#SBATCH -q public
#SBATCH -J qwen3.5-27b-tp2
#SBATCH -N 1
#SBATCH -G a100:2
#SBATCH -C a100_80
#SBATCH -c 16
#SBATCH --mem=120G
#SBATCH -t 0-06:00
#SBATCH -o /scratch/sghos104/SER531Project/SER531Project_Team3/slm/jobs/logs/qwen3.5-27b-tp2_%j.log
# Fallback for Qwen3.5-27B: two A100s with tensor parallel 2 (only if one 80 GB GPU is not enough).
/scratch/sghos104/SER531Project/SER531Project_Team3/slm/jobs/run_model.sh 27b 2
