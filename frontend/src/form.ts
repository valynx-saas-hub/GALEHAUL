export type TripFormValues = {
  origin: string;
  destination: string;
  originCountry: string;
  destinationCountry: string;
  departureLocal: string;
  loadLb: string;
  intervalMiles: 10 | 25 | 50;
};

export type TripFormErrors = Partial<Record<keyof TripFormValues, string>>;

export function validateTripForm(values: TripFormValues): TripFormErrors {
  const errors: TripFormErrors = {};
  const origin = values.origin.trim();
  const destination = values.destination.trim();
  const load = Number(values.loadLb);

  if (origin.length < 2 || origin.length > 120) {
    errors.origin = "Enter an origin between 2 and 120 characters.";
  }
  if (destination.length < 2 || destination.length > 120) {
    errors.destination = "Enter a destination between 2 and 120 characters.";
  }
  if (
    origin.length >= 2 &&
    destination.length >= 2 &&
    origin.toLowerCase() === destination.toLowerCase()
  ) {
    errors.destination = "Origin and destination must be different places.";
  }
  if (!values.departureLocal) {
    errors.departureLocal = "Enter a departure date and time.";
  }
  if (!Number.isInteger(load) || load < 1 || load > 80000) {
    errors.loadLb = "Load must be a whole number from 1 to 80,000 lb.";
  }
  return errors;
}
