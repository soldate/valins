FROM python:3.12-slim
WORKDIR /app
COPY pyproject.toml .
COPY src src
RUN pip install --no-cache-dir .
RUN mkdir /vault /wallet /requests /genesis /n1 /n2 /n3 /n4 && chown 10001 /vault /wallet /requests /genesis /n1 /n2 /n3 /n4
USER 10001
CMD ["valins","demo"]
