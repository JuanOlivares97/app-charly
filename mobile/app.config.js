// Completa app.json con el archivo de Firebase, necesario para recibir push en Android.
// google-services.json no se versiona: en EAS llega por la variable de tipo archivo GOOGLE_SERVICES_JSON.
module.exports = ({ config }) => ({
  ...config,
  android: {
    ...config.android,
    googleServicesFile: process.env.GOOGLE_SERVICES_JSON ?? './google-services.json',
  },
});
