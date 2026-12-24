# OBiMan-Planner: rule layer and skill world model, without the paid VLM.
#
#   docker build -t osrr/zixin-tang__obiman:demo .
#   docker run --rm --network none osrr/zixin-tang__obiman:demo
#
# The planner needs gpt-4o through a third-party proxy, and OBiMan-Bench is not
# published. This demo therefore feeds the unchanged planner with HAND-WRITTEN
# answers from a stub inside the container. It needs no API key and no network.
# The results test the authors' rules and loop; they are not the paper's results.
FROM python:3.10-slim-bookworm

RUN apt-get update \
 && apt-get install -y --no-install-recommends libgl1 libglib2.0-0 \
 && rm -rf /var/lib/apt/lists/*

WORKDIR /opt/OBiMan
COPY requirements.txt ./
# Two pins of requirements.txt cannot be installed: opencv_python is pinned twice
# (4.9.0.80 and 4.10.0.84; the newer one is kept) and Pillow 11.2.0 is not on PyPI
# (11.2.1 is).
RUN sed -e '/^opencv_python==4.9.0.80/d' -e 's/^Pillow==11.2.0/Pillow==11.2.1/' \
        requirements.txt > /tmp/requirements.txt \
 && pip install --no-cache-dir -r /tmp/requirements.txt \
 && rm /tmp/requirements.txt

COPY *.py ./
COPY prompts ./prompts
COPY figs ./figs
COPY docker/demo ./docker/demo

# Use the price table bundled with litellm instead of downloading it.
ENV LITELLM_LOCAL_MODEL_COST_MAP=True PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1

RUN useradd --create-home --uid 1000 demo
USER demo
CMD ["python", "docker/demo/run_demo.py"]
