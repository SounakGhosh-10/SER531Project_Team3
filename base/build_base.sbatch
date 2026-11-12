#!/bin/bash
#SBATCH -A grp_bshettah
#SBATCH -p public
#SBATCH -q public
#SBATCH -J base-graph
#SBATCH -c 4
#SBATCH --mem=48G
#SBATCH -t 0-03:00
#SBATCH -o /scratch/sghos104/SER531Project/SER531Project_Team3/base/build_base_%j.log
cd /scratch/sghos104/SER531Project/SER531Project_Team3
hostname; date
/scratch/sghos104/venvs/slm/bin/python -u base/build_base.py --resume
date
