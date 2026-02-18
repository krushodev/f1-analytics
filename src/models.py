from sqlalchemy import (
    Column,
    Date,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    UniqueConstraint,
)
from sqlalchemy.orm import declarative_base, relationship

Base = declarative_base()

# ---------------------------------------------------------------------------
# Dimension tables
# ---------------------------------------------------------------------------

class DimDriver(Base):
    __tablename__ = "dim_drivers"

    driver_id = Column(Integer, primary_key=True, autoincrement=True)
    full_name = Column(String(120), nullable=False, unique=True)
    abbreviation = Column(String(10))
    nationality = Column(String(60))
    number = Column(Integer)

    results = relationship("FactResult", back_populates="driver")
    laps = relationship("FactLap", back_populates="driver")
    pit_stops = relationship("FactPitStop", back_populates="driver")
    qualifying = relationship("FactQualifying", back_populates="driver")

    def __repr__(self) -> str:
        return f"<DimDriver {self.full_name}>"


class DimTeam(Base):
    __tablename__ = "dim_teams"

    team_id = Column(Integer, primary_key=True, autoincrement=True)
    team_name = Column(String(120), nullable=False, unique=True)
    team_color = Column(String(10))  # hex color e.g. #FF0000

    results = relationship("FactResult", back_populates="team")
    laps = relationship("FactLap", back_populates="team")
    pit_stops = relationship("FactPitStop", back_populates="team")
    qualifying = relationship("FactQualifying", back_populates="team")

    def __repr__(self) -> str:
        return f"<DimTeam {self.team_name}>"


class DimCircuit(Base):
    __tablename__ = "dim_circuits"

    circuit_id = Column(Integer, primary_key=True, autoincrement=True)
    circuit_name = Column(String(200), nullable=False, unique=True)
    country = Column(String(100))
    locality = Column(String(150))

    races = relationship("DimCalendar", back_populates="circuit")

    def __repr__(self) -> str:
        return f"<DimCircuit {self.circuit_name}>"


class DimCalendar(Base):
    __tablename__ = "dim_calendar"

    race_id = Column(Integer, primary_key=True, autoincrement=True)
    year = Column(Integer, nullable=False)
    round = Column(Integer, nullable=False)
    circuit_id = Column(Integer, ForeignKey("dim_circuits.circuit_id"))
    event_name = Column(String(200), nullable=False)
    country = Column(String(100))
    event_date = Column(Date)
    event_format = Column(String(30))  # conventional, sprint_shootout, sprint_qualifying, sprint

    circuit = relationship("DimCircuit", back_populates="races")
    results = relationship("FactResult", back_populates="race")
    laps = relationship("FactLap", back_populates="race")
    pit_stops = relationship("FactPitStop", back_populates="race")
    qualifying = relationship("FactQualifying", back_populates="race")

    __table_args__ = (
        UniqueConstraint("year", "round", name="uq_calendar_year_round"),
    )

    def __repr__(self) -> str:
        return f"<DimCalendar {self.year} R{self.round} – {self.event_name}>"


# ---------------------------------------------------------------------------
# Fact tables
# ---------------------------------------------------------------------------

class FactResult(Base):
    __tablename__ = "fact_results"

    result_id = Column(Integer, primary_key=True, autoincrement=True)
    driver_id = Column(Integer, ForeignKey("dim_drivers.driver_id"), nullable=False)
    team_id = Column(Integer, ForeignKey("dim_teams.team_id"), nullable=False)
    race_id = Column(Integer, ForeignKey("dim_calendar.race_id"), nullable=False)
    points = Column(Float, default=0.0)
    grid_position = Column(Integer)
    final_position = Column(Integer)  # NULL when DNF
    status = Column(String(60))
    fastest_lap_time = Column(Float)    # seconds – driver's fastest lap
    fastest_lap_number = Column(Integer)
    total_race_time = Column(Float)     # seconds

    driver = relationship("DimDriver", back_populates="results")
    team = relationship("DimTeam", back_populates="results")
    race = relationship("DimCalendar", back_populates="results")

    __table_args__ = (
        Index("ix_fact_results_driver", "driver_id"),
        Index("ix_fact_results_team", "team_id"),
        Index("ix_fact_results_race", "race_id"),
    )


class FactLap(Base):
    __tablename__ = "fact_laps"

    lap_id = Column(Integer, primary_key=True, autoincrement=True)
    driver_id = Column(Integer, ForeignKey("dim_drivers.driver_id"), nullable=False)
    team_id = Column(Integer, ForeignKey("dim_teams.team_id"), nullable=False)
    race_id = Column(Integer, ForeignKey("dim_calendar.race_id"), nullable=False)
    lap_number = Column(Integer, nullable=False)
    lap_time = Column(Float)       # seconds
    s1_time = Column(Float)        # seconds
    s2_time = Column(Float)        # seconds
    s3_time = Column(Float)        # seconds
    compound = Column(String(20))  # SOFT, MEDIUM, HARD, INTERMEDIATE, WET
    tyre_life = Column(Integer)    # laps on current set
    position = Column(Integer)     # position at end of lap
    is_pit_out_lap = Column(Integer, default=0)  # 1 if pit out lap
    is_pit_in_lap = Column(Integer, default=0)   # 1 if pit in lap

    driver = relationship("DimDriver", back_populates="laps")
    team = relationship("DimTeam", back_populates="laps")
    race = relationship("DimCalendar", back_populates="laps")

    __table_args__ = (
        Index("ix_fact_laps_driver", "driver_id"),
        Index("ix_fact_laps_team", "team_id"),
        Index("ix_fact_laps_race", "race_id"),
        Index("ix_fact_laps_race_driver_lap", "race_id", "driver_id", "lap_number"),
    )


class FactPitStop(Base):
    __tablename__ = "fact_pit_stops"

    pit_stop_id = Column(Integer, primary_key=True, autoincrement=True)
    driver_id = Column(Integer, ForeignKey("dim_drivers.driver_id"), nullable=False)
    team_id = Column(Integer, ForeignKey("dim_teams.team_id"), nullable=False)
    race_id = Column(Integer, ForeignKey("dim_calendar.race_id"), nullable=False)
    stop_number = Column(Integer, nullable=False)
    lap_number = Column(Integer)
    pit_duration = Column(Float)     # seconds in pit lane
    compound_before = Column(String(20))
    compound_after = Column(String(20))

    driver = relationship("DimDriver", back_populates="pit_stops")
    team = relationship("DimTeam", back_populates="pit_stops")
    race = relationship("DimCalendar", back_populates="pit_stops")

    __table_args__ = (
        Index("ix_fact_pit_stops_driver", "driver_id"),
        Index("ix_fact_pit_stops_race", "race_id"),
    )


class FactQualifying(Base):
    __tablename__ = "fact_qualifying"

    qualifying_id = Column(Integer, primary_key=True, autoincrement=True)
    driver_id = Column(Integer, ForeignKey("dim_drivers.driver_id"), nullable=False)
    team_id = Column(Integer, ForeignKey("dim_teams.team_id"), nullable=False)
    race_id = Column(Integer, ForeignKey("dim_calendar.race_id"), nullable=False)
    q1_time = Column(Float)  # seconds
    q2_time = Column(Float)  # seconds
    q3_time = Column(Float)  # seconds
    position = Column(Integer)

    driver = relationship("DimDriver", back_populates="qualifying")
    team = relationship("DimTeam", back_populates="qualifying")
    race = relationship("DimCalendar", back_populates="qualifying")

    __table_args__ = (
        Index("ix_fact_qualifying_driver", "driver_id"),
        Index("ix_fact_qualifying_race", "race_id"),
    )
