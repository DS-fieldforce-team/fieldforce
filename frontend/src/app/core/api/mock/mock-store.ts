import { Injectable } from '@angular/core';
import { SeedData, buildSeed } from './mock-data';

/**
 * Single source of in-memory truth for the mock API services.
 *
 * Writes done through one mock (e.g. creating a customer) are visible through
 * another (e.g. listing sites by customer), so demos feel live. One instance
 * per injector: tests get a fresh store per TestBed, so no test pollution.
 */
@Injectable({ providedIn: 'root' })
export class MockStore {
  private state: SeedData = buildSeed();

  private nextUserId = this.state.users.length + 1;
  private nextCustomerId = this.state.customers.length + 1;
  private nextSiteId = this.state.sites.length + 1;
  private nextJobId = this.state.jobs.length + 1;
  private nextPhotoId = 1000;

  get users() {
    return this.state.users;
  }
  get customers() {
    return this.state.customers;
  }
  get sites() {
    return this.state.sites;
  }
  get jobs() {
    return this.state.jobs;
  }
  get history() {
    return this.state.history;
  }
  get reports() {
    return this.state.reports;
  }
  get duty() {
    return this.state.duty;
  }
  get locations() {
    return this.state.locations;
  }

  newUserId(): number {
    return this.nextUserId++;
  }
  newCustomerId(): number {
    return this.nextCustomerId++;
  }
  newSiteId(): number {
    return this.nextSiteId++;
  }
  newJobId(): number {
    return this.nextJobId++;
  }
  newPhotoId(): number {
    return this.nextPhotoId++;
  }

  /** Reset to the original seed. Useful when a test wants the full fixtures back. */
  reset(): void {
    this.state = buildSeed();
    this.nextUserId = this.state.users.length + 1;
    this.nextCustomerId = this.state.customers.length + 1;
    this.nextSiteId = this.state.sites.length + 1;
    this.nextJobId = this.state.jobs.length + 1;
    this.nextPhotoId = 1000;
  }
}
