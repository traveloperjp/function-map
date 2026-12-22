export function logRequest(request, response, next) {
  console.log(request.url);
  next();
}

export function handleError(error, request, response, next) {
  response.status(500).send(error.message);
}
