ARG JAVA_VERSION
FROM eclipse-temurin:${JAVA_VERSION}-jre
WORKDIR /app
COPY Server.class .
CMD ["java", "Server"]
