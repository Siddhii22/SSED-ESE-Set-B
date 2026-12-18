FROM maven:3.9-eclipse-temurin-17-alpine AS build
WORKDIR /app
COPY pom.xml .
COPY src src
RUN --mount=type=cache,target=/root/.m2 mvn -B -ntp package

FROM eclipse-temurin:17-jre-alpine
COPY --from=build /app/target/food-api-1.0.0.jar /app.jar
USER 10001
EXPOSE 8080
ENTRYPOINT ["java","-jar","/app.jar"]
