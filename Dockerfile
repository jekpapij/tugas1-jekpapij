FROM quay.io/jupyter/datascience-notebook:latest

LABEL description="Tugas 1 Analisis Big Data - Hotspot Karhutla Indonesia (Polars + DuckDB + Plotly)"

USER root
COPY requirements.txt /tmp/requirements.txt
RUN pip install --no-cache-dir -r /tmp/requirements.txt

USER ${NB_UID}
WORKDIR /home/jovyan/work
# Data besar dan hasil olahan dikecualikan lewat .dockerignore
COPY --chown=${NB_UID}:${NB_GID} . /home/jovyan/work

EXPOSE 8888

# Hanya untuk penggunaan lokal; akses JupyterLab tanpa password atau token.
CMD ["start-notebook.py", "--ServerApp.token=", "--ServerApp.password="]
