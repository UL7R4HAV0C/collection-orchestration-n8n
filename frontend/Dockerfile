FROM node:22-alpine
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci
# Source is volume-mounted for hot reload, not copied here
EXPOSE 5173
CMD ["npm", "run", "dev"]
