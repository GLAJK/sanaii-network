.PHONY: install train train-fast test demo run docker-build docker-run clean

install:
	pip install -r requirements.txt

train:            ## generate data, train, evaluate (~2 min, includes OCR benchmark)
	python -m sanaii_ai.train_all

train-fast:       ## same, without the slow OCR benchmark (used by CI)
	python -m sanaii_ai.train_all --fast

test:
	python -m unittest discover -s tests -v

demo:
	python demo.py

run:
	python -m sanaii_ai.api

docker-build:
	docker build -t sanaii-ai-service .

docker-run:
	docker run --rm -p 8000:8000 --env-file .env sanaii-ai-service

clean:
	find . -name __pycache__ -type d -prune -exec rm -rf {} +
